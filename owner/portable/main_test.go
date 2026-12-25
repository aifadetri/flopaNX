package main

import (
	"archive/tar"
	"bytes"
	"compress/gzip"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"

	crypt "github.com/sergeymakinen/go-crypt/sha512"
)

const removable = `{"Drive":"F","Disk":3,"Serial":"123","Volume":"volume-id","Bus":"USB","Unsafe":false,"Style":"MBR","FS":"FAT32","Free":8192000,"Part":1,"Size":1073741824,"LinuxType":131}`
const removableLinux = `{"name":"sda","type":"disk","tran":"usb","rm":false,"pttype":"dos","size":14361296896,"children":[{"name":"sda1","type":"part","maj:min":"8:1","parttype":"0xc","fstype":"vfat","label":"FLOPAOS","uuid":"8119-CDC8","size":1073741824,"mountpoint":"/media/me/FLOPAOS"},{"name":"sda2","type":"part","parttype":"0x83","mountpoint":null}]}`

func TestWindowsCard(t *testing.T) {
	parse := func(s string) (card, error) { return windowsCard([]byte("[" + s + "]")) }
	c, err := parse(removable)
	if err != nil || c.Root != `F:\` {
		t.Fatal(c, err)
	}
	for _, bad := range []string{"", removable + "," + removable, strings.Replace(removable, "USB", "SATA", 1), strings.Replace(removable, "false", "true", 1), strings.Replace(removable, "131", "7", 1), strings.Replace(removable, "FAT32", "NTFS", 1), strings.Replace(removable, "8192000", "1", 1)} {
		if _, err := parse(bad); err == nil {
			t.Fatal("unsafe disk accepted", bad)
		}
	}
}
func TestLinuxCard(t *testing.T) {
	parse := func(s string) (card, error) { return linuxCard([]byte(`{"blockdevices":[` + s + `]}`)) }
	c, err := parse(removableLinux)
	if err != nil || c.Root != "/media/me/FLOPAOS" {
		t.Fatal(c, err)
	}
	mmc := strings.ReplaceAll(strings.ReplaceAll(removableLinux, `"sda"`, `"mmcblk0"`), "sda", "mmcblk0p")
	if _, err = parse(strings.Replace(mmc, "usb", "mmc", 1)); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []string{"", removableLinux + "," + removableLinux, strings.Replace(removableLinux, "usb", "sata", 1), strings.Replace(removableLinux, "0x83", "0x07", 1), strings.Replace(removableLinux, "null", `"/"`, 1), strings.Replace(removableLinux, "/media/me/FLOPAOS", "", 1), strings.Replace(removableLinux, "vfat", "ext4", 1)} {
		if _, err := parse(bad); err == nil {
			t.Fatal("unsafe disk accepted", bad)
		}
	}
}
func TestPasswordAndArchive(t *testing.T) {
	for _, bad := range []string{"short", strings.Repeat("x", 65), " long enough password", "long enough password ", "longpassword\t", "longpassword☁"} {
		if validate([]byte(bad)) == nil {
			t.Fatal("invalid password accepted")
		}
	}
	pass := "test password only"
	b, err := payload([]byte(pass))
	if err != nil {
		t.Fatal(err)
	}
	gz, err := gzip.NewReader(bytes.NewReader(b))
	if err != nil {
		t.Fatal(err)
	}
	defer gz.Close()
	tr := tar.NewReader(gz)
	for i, name := range []string{unitPath, programPath, requestPath, linkPath} {
		h, e := tr.Next()
		if e != nil || h.Name != name || h.Uid != 0 || h.Gid != 0 || h.Mode != []int64{0644, 0700, 0600, 0644}[i] {
			t.Fatal(h, e)
		}
		data, e := io.ReadAll(tr)
		if e != nil || bytes.Contains(data, []byte(pass)) {
			t.Fatal("invalid contents")
		}
		if name == requestPath {
			if !bytes.HasPrefix(data, []byte("flopa:$6$")) || crypt.Check(strings.TrimSuffix(string(data[6:]), "\n"), pass) != nil {
				t.Fatal("invalid password hash")
			}
		}
		if name == linkPath && (h.Linkname != "../flopanx-owner.service" || h.Typeflag != tar.TypeSymlink) {
			t.Fatal("invalid link")
		}
	}
	if _, err = tr.Next(); err != io.EOF {
		t.Fatal("unexpected member")
	}
}
func TestStage(t *testing.T) {
	c := card{Root: t.TempDir(), Identity: "initial"}
	if err := os.MkdirAll(c.boot(), 0700); err != nil {
		t.Fatal(err)
	}
	dst := filepath.Join(c.boot(), update)
	data := []byte("test")
	count := 0
	swap := func() (card, error) {
		count++
		if count == 1 {
			return c, nil
		}
		return card{Root: c.Root, Identity: "replacement"}, nil
	}
	if err := stage(c, data, swap); err == nil {
		t.Fatal("accepted card swap")
	}
	if files, _ := os.ReadDir(c.boot()); len(files) != 0 {
		t.Fatal("leftover files")
	}
	probe := func() (card, error) { return c, nil }
	if err := stage(c, data, probe); err != nil {
		t.Fatal(err)
	}
	if err := stage(c, []byte("changed"), probe); err == nil {
		t.Fatal("overwrote a pending update")
	}
	if err := verify(dst, data); err != nil {
		t.Fatal(err)
	}
}
