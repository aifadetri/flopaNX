// flopaNX owner setup for Windows and Linux. Only writes to a mounted FAT volume.
//
//go:generate python3 -I -B generate.py
package main

import (
	"archive/tar"
	"bytes"
	"compress/gzip"
	"crypto/sha256"
	"crypto/subtle"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"strings"

	crypt "github.com/sergeymakinen/go-crypt/sha512"
	"golang.org/x/term"
)

const label = "FLOPAOS"
const update = "update.tar.gz"

type card struct {
	Root, Disk, Identity string
}

func (c card) boot() string { return filepath.Join(c.Root, "switchroot", "ubuntu-noble") }

func one(cards []card) (card, error) {
	switch len(cards) {
	case 0:
		return card{}, errors.New("no mounted FLOPAOS card found. Shut down the Switch, insert the microSD into a card reader and mount the FAT32 volume. Decline all format prompts")
	case 1:
		return cards[0], nil
	default:
		return card{}, errors.New("multiple FLOPAOS cards found. Connect only the card you want to configure")
	}
}

func checkFiles(c card) error {
	boot := c.boot()
	init := filepath.Join(boot, "initramfs")
	resolved, err := filepath.EvalSymlinks(init)
	if err != nil || resolved != init {
		return errors.New("expected the original switchroot/ubuntu-noble/initramfs on FLOPAOS")
	}
	f, err := os.Open(init)
	if err != nil {
		return err
	}
	defer f.Close()
	h := sha256.New()
	if _, err = io.Copy(h, io.LimitReader(f, 256<<20)); err != nil {
		return err
	}
	if fmt.Sprintf("%x", h.Sum(nil)) != initDigest {
		return errors.New("unexpected boot files. This tool requires the stock flopaNX 0.7 image")
	}
	for _, file := range []string{update, ".reinit", "modules.tar.gz"} {
		_, err = os.Lstat(filepath.Join(boot, file))
		if err == nil {
			return fmt.Errorf("%s is already pending. Boot that update first", file)
		}
		if !os.IsNotExist(err) {
			return err
		}
	}
	return nil
}

func target() (card, error) {
	c, err := discover()
	if err != nil {
		return card{}, err
	}
	return c, checkFiles(c)
}

func validate(p []byte) error {
	if len(p) < 12 || len(p) > 64 || p[0] == ' ' || p[len(p)-1] == ' ' {
		return errors.New("use 12-64 printable ASCII characters without outer spaces")
	}
	for _, b := range p {
		if b < 32 || b > 126 {
			return errors.New("use printable ASCII characters only")
		}
	}
	return nil
}

func payload(secret []byte) ([]byte, error) {
	if err := validate(secret); err != nil {
		return nil, err
	}
	hash, err := crypt.NewHash(string(secret), crypt.ImplicitRounds)
	if err != nil {
		return nil, err
	}
	// The existing one-shot enrollment job accepts only the implicit rounds format.
	hash = strings.Replace(hash, "$6$rounds=5000$", "$6$", 1)
	if !regexp.MustCompile(`^\$6\$[a-zA-Z0-9./]{16}\$[a-zA-Z0-9./]{86}$`).MatchString(hash) {
		return nil, errors.New("unexpected password format")
	}
	var buf bytes.Buffer
	gz := gzip.NewWriter(&buf)
	tw := tar.NewWriter(gz)
	for _, file := range []struct {
		name string
		mode int64
		body string
	}{
		{unitPath, 0644, unitBody}, {programPath, 0700, programBody}, {requestPath, 0600, "flopa:" + hash + "\n"},
	} {
		if err = tw.WriteHeader(&tar.Header{Name: file.name, Mode: file.mode, Size: int64(len(file.body)), Format: tar.FormatUSTAR}); err != nil {
			return nil, err
		}
		if _, err = io.WriteString(tw, file.body); err != nil {
			return nil, err
		}
	}
	if err = tw.WriteHeader(&tar.Header{Name: linkPath, Typeflag: tar.TypeSymlink, Mode: 0644, Linkname: "../flopanx-owner.service", Format: tar.FormatUSTAR}); err != nil {
		return nil, err
	}
	if err = tw.Close(); err != nil {
		return nil, err
	}
	if err = gz.Close(); err != nil {
		return nil, err
	}
	return buf.Bytes(), nil
}

func verify(path string, data []byte) error {
	f, err := os.Open(path)
	if err != nil {
		return err
	}
	defer f.Close()
	b, err := io.ReadAll(io.LimitReader(f, int64(len(data))+1))
	if err != nil {
		return err
	}
	if !bytes.Equal(b, data) {
		return errors.New("read-back failed. Check the card before booting")
	}
	return nil
}

func stage(c card, data []byte, probe func() (card, error)) error {
	check := func() error {
		now, err := probe()
		if err != nil {
			return err
		}
		if now != c {
			return errors.New("card changed during setup")
		}
		return nil
	}
	if err := check(); err != nil {
		return err
	}
	tmp, err := os.CreateTemp(c.boot(), "owner-*.part")
	if err != nil {
		return err
	}
	src := tmp.Name()
	orig, err := tmp.Stat()
	if err != nil {
		tmp.Close()
		return err
	}
	defer func() {
		if info, e := os.Lstat(src); e == nil && os.SameFile(orig, info) {
			os.Remove(src)
		}
	}()
	_, err = tmp.Write(data)
	if err == nil {
		err = tmp.Sync()
	}
	closeErr := tmp.Close()
	if err != nil {
		return err
	}
	if closeErr != nil {
		return closeErr
	}
	if err = verify(src, data); err != nil {
		return err
	}
	if err = check(); err != nil {
		return err
	}
	dst := filepath.Join(c.boot(), update)
	if err = publish(src, dst); err != nil {
		return fmt.Errorf("cannot safely install the update: %w", err)
	}
	return verify(dst, data)
}

func prompt() (data []byte, err error) {
	fd := int(os.Stdin.Fd())
	if !term.IsTerminal(fd) || !term.IsTerminal(int(os.Stdout.Fd())) {
		return nil, errors.New("run this tool in a private local terminal")
	}
	fmt.Println("This enables password-protected sudo for flopa on the Switch. Automatic login stays on.")
	fmt.Println("For an existing password, use Terminal > Admin on the Switch instead.")
	fmt.Print("Type YES to continue: ")
	var ok string
	if _, err = fmt.Scanln(&ok); err != nil || ok != "YES" {
		return nil, errors.New("cancelled. Card unchanged")
	}
	fmt.Print("New unique password (12-64 printable ASCII characters): ")
	first, err := term.ReadPassword(fd)
	fmt.Println()
	defer clear(first)
	if err != nil {
		return nil, err
	}
	if err = validate(first); err != nil {
		return nil, err
	}
	fmt.Print("Repeat password: ")
	second, err := term.ReadPassword(fd)
	fmt.Println()
	defer clear(second)
	if err != nil {
		return nil, err
	}
	if subtle.ConstantTimeCompare(first, second) != 1 {
		return nil, errors.New("passwords do not match. Card unchanged")
	}
	return payload(first)
}

func run() error {
	check := len(os.Args) == 2 && os.Args[1] == "--check"
	if len(os.Args) > 1 && !check {
		return errors.New("usage: flopaNX-Owner [--check]")
	}
	fmt.Println("flopaNX | Owner setup")
	c, err := target()
	if err != nil {
		return err
	}
	fmt.Printf("Verified FLOPAOS at %q on %q\n", c.Root, c.Disk)
	if check {
		fmt.Println("Check passed. No files written.")
		return nil
	}
	data, err := prompt()
	if err != nil {
		return err
	}
	defer clear(data)
	if err = stage(c, data, target); err != nil {
		return err
	}
	fmt.Println("Update verified. Keep the card and update private. Safely eject the entire card using your OS.")
	fmt.Println("Boot flopaNX and open + > Terminal > Admin > Check sudo to finish verification.")
	return nil
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "Owner setup stopped:", err)
		os.Exit(1)
	}
}
