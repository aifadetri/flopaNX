// flopaNX 0.7 image downloader. This program only produces a regular file.
// It never opens a physical disk for writing or invokes a shell.
package main

import (
	"archive/zip"
	"bytes"
	"compress/gzip"
	"crypto/sha256"
	_ "embed"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"sync"
	"time"

	"github.com/bodgit/sevenzip"
)

const (
	MiB        = 1 << 20
	block      = 4096
	chunk      = 8 * MiB
	imageName  = "flopaNX-0.7.img"
	imageSHA   = "54982ff00f9215aa7aea9b2299adbb8daeabae204b5b7545c2eed19b76f7e7cf"
	imageSize  = int64(13696 * MiB)
	partition  = 1028
	prefixSize = 52 * MiB
)

//go:embed assets.json
var assetData []byte

//go:embed refs.json
var referenceData []byte

type Asset struct {
	Name, URL, SHA256 string
	Size              int64
	Chunks            []string
}
type Ref struct {
	Archive, Name  string
	Offset, Length int
}

var client = &http.Client{Timeout: 150 * time.Second, CheckRedirect: func(req *http.Request, via []*http.Request) error {
	if req.URL.Scheme != "https" || len(via) > 8 {
		return errors.New("invalid download redirect")
	}
	return nil
}}

func sum(buf []byte) string { return fmt.Sprintf("%x", sha256.Sum256(buf)) }
func checkFile(path, want string, size int64) error {
	f, err := os.Open(path)
	if err != nil {
		return err
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil {
		return err
	}
	if !st.Mode().IsRegular() || st.Size() != size {
		return fmt.Errorf("wrong size for %s", path)
	}
	h := sha256.New()
	if _, err = io.Copy(h, f); err != nil {
		return err
	}
	if fmt.Sprintf("%x", h.Sum(nil)) != want {
		return fmt.Errorf("SHA-256 mismatch for %s", path)
	}
	return nil
}

func fetch(a Asset, i int, buf []byte) error {
	start := int64(i) * chunk
	end := start + int64(len(buf)) - 1
	req, err := http.NewRequest(http.MethodGet, a.URL, nil)
	if err != nil {
		return err
	}
	req.Header.Set("Range", fmt.Sprintf("bytes=%d-%d", start, end))
	req.Header.Set("Accept-Encoding", "identity")
	req.Header.Set("User-Agent", "flopaNX-Image/0.7")
	resp, err := client.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode == 206 {
		if resp.Header.Get("Content-Range") != fmt.Sprintf("bytes %d-%d/%d", start, end, a.Size) {
			return errors.New("unexpected server range")
		}
	} else if resp.StatusCode != 200 || int64(len(buf)) != a.Size {
		return fmt.Errorf("expected a byte range, received %s", resp.Status)
	}
	if _, err := io.ReadFull(resp.Body, buf); err != nil {
		return err
	}
	if sum(buf) != a.Chunks[i] {
		return fmt.Errorf("chunk %d failed SHA-256 verification", i+1)
	}
	return nil
}

func download(a Asset, cache string, offline bool) (string, error) {
	path := filepath.Join(cache, a.Name)
	if _, err := os.Lstat(path); err == nil {
		fmt.Println("Checking", a.Name)
		if err := checkFile(path, a.SHA256, a.Size); err != nil {
			return "", err
		}
		return path, nil
	}
	if offline {
		return "", fmt.Errorf("offline input missing: %s", path)
	}
	tmp := path + ".part"
	if fi, err := os.Lstat(tmp); err == nil && !fi.Mode().IsRegular() {
		return "", errors.New("invalid partial download")
	}
	f, err := os.OpenFile(tmp, os.O_CREATE|os.O_RDWR, 0600)
	if err != nil {
		return "", err
	}
	defer f.Close()
	if err = f.Truncate(a.Size); err != nil {
		return "", err
	}
	fmt.Println("Downloading", a.Name)
	var wg sync.WaitGroup
	var mu sync.Mutex
	var first error
	next, done, last := 0, 0, -1
	for worker := 0; worker < 4; worker++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			data := make([]byte, chunk)
			for {
				mu.Lock()
				i := next
				next++
				stop := first != nil || i >= len(a.Chunks)
				mu.Unlock()
				if stop {
					return
				}
				off := int64(i) * chunk
				buf := data[:min(int64(chunk), a.Size-off)]
				_, err := f.ReadAt(buf, off)
				if err != nil || sum(buf) != a.Chunks[i] {
					for attempt := 0; attempt < 5; attempt++ {
						if attempt > 0 {
							time.Sleep(time.Second * time.Duration(attempt*2))
						}
						err = fetch(a, i, buf)
						if err == nil {
							break
						}
					}
					if err == nil {
						_, err = f.WriteAt(buf, off)
					}
				}
				mu.Lock()
				if err != nil {
					if first == nil {
						first = err
					}
					mu.Unlock()
					return
				}
				done += len(buf)
				pct := int(int64(done) * 100 / a.Size)
				if pct != last {
					fmt.Printf("\r%3d%%   %4d / %4d MiB", pct, done/MiB, (a.Size+MiB-1)/MiB)
					last = pct
				}
				mu.Unlock()
			}
		}()
	}
	wg.Wait()
	fmt.Println()
	if first != nil {
		return "", first
	}
	if err = f.Sync(); err != nil {
		return "", err
	}
	if err = f.Close(); err != nil {
		return "", err
	}
	if err = checkFile(tmp, a.SHA256, a.Size); err != nil {
		return "", err
	}
	if err = os.Rename(tmp, path); err != nil {
		return "", err
	}
	return path, nil
}

// A tag for each 4 KiB block selects a zero block, a block from Switchroot,
// or a literal flopaNX block. Nonzero blocks keep their original offsets.
func merge(patch io.Reader, dst, src []byte) error {
	var tags [MiB / block]byte
	if _, err := io.ReadFull(patch, tags[:]); err != nil {
		return err
	}
	clear(dst)
	for i, t := range tags {
		j := i * block
		switch t {
		case 0:
		case 1:
			if len(src) != MiB {
				return errors.New("unexpected source reference")
			}
			copy(dst[j:j+block], src[j:j+block])
		case 2:
			if _, err := io.ReadFull(patch, dst[j:j+block]); err != nil {
				return err
			}
		default:
			return errors.New("invalid image block type")
		}
	}
	return nil
}

func assemble(names []string, out io.WriterAt) error {
	z, err := zip.OpenReader(names[0])
	if err != nil {
		return err
	}
	defer z.Close()
	root, err := sevenzip.OpenReader(names[1])
	if err != nil {
		return err
	}
	defer root.Close()
	p, err := os.Open(names[2])
	if err != nil {
		return err
	}
	defer p.Close()
	delta, err := gzip.NewReader(p)
	if err != nil {
		return err
	}
	defer delta.Close()
	var magic [8]byte
	if _, err = io.ReadFull(delta, magic[:]); err != nil || string(magic[:]) != "FNX7IMG1" {
		return errors.New("invalid image format")
	}
	var refs []Ref
	if err = json.Unmarshal(referenceData, &refs); err != nil {
		return err
	}
	prefix := make([]byte, prefixSize)
	dst := make([]byte, MiB)
	source := make([]byte, MiB)
	zero := make([]byte, MiB)
	index := 0
	step := func(src []byte) error {
		if err := merge(delta, dst, src); err != nil {
			return err
		}
		pos := index * MiB
		if pos < prefixSize {
			copy(prefix[pos:pos+MiB], dst)
		} else if !bytes.Equal(dst, zero) {
			if _, err := out.WriteAt(dst, int64(pos)); err != nil {
				return err
			}
		}
		index++
		if index%128 == 0 {
			fmt.Printf("\rBuilding image  %3d%%", int64(index)*MiB*100/imageSize)
		}
		return nil
	}
	for index < partition {
		if err = step(nil); err != nil {
			return err
		}
	}
	loaded := 0
	inject := func(archive, name string, open func() (io.ReadCloser, error)) error {
		for _, ref := range refs {
			if ref.Archive != archive || ref.Name != name {
				continue
			}
			if ref.Offset < 0 || ref.Length <= 0 || ref.Offset+ref.Length > len(prefix) {
				return errors.New("invalid boot file bounds")
			}
			r, e := open()
			if e != nil {
				return e
			}
			_, e = io.ReadFull(r, prefix[ref.Offset:ref.Offset+ref.Length])
			r.Close()
			if e != nil {
				return e
			}
			loaded++
		}
		return nil
	}
	for _, file := range z.File {
		if err = inject("hekate", file.Name, file.Open); err != nil {
			return err
		}
	}
	parts := 0
	for _, file := range root.File {
		if file.Name == fmt.Sprintf("switchroot/install/l4t.%02d", parts) {
			r, err := file.Open()
			if err != nil {
				return err
			}
			for n := uint64(0); n < file.UncompressedSize; n += MiB {
				if _, err = io.ReadFull(r, source); err != nil {
					r.Close()
					return err
				}
				if err = step(source); err != nil {
					r.Close()
					return err
				}
			}
			if err = r.Close(); err != nil {
				return err
			}
			parts++
		} else if err = inject("base", file.Name, file.Open); err != nil {
			return err
		}
	}
	if parts != 2 || index != partition+7416 || loaded != len(refs) {
		return fmt.Errorf("incomplete upstream files (%d partitions, %d references)", parts, loaded)
	}
	if _, err = out.WriteAt(prefix, 0); err != nil {
		return err
	}
	for int64(index)*MiB < imageSize {
		if err = step(nil); err != nil {
			return err
		}
	}
	if _, err = delta.Read(magic[:]); err != io.EOF {
		return errors.New("invalid end of image bundle")
	}
	fmt.Println("\rBuilding image  100%")
	return nil
}

func run() error {
	home, err := os.UserHomeDir()
	if err != nil {
		return err
	}
	dir := flag.String("dir", filepath.Join(home, "Downloads", "flopaNX-0.7"), "folder for image and downloads")
	offline := flag.Bool("offline", false, "only use already verified downloads in the cache")
	flag.Parse()
	if flag.NArg() != 0 {
		return errors.New("use -dir to select an output folder")
	}
	folder, err := filepath.Abs(*dir)
	if err != nil {
		return err
	}
	if runtime.GOARCH != "arm64" && runtime.GOARCH != "amd64" {
		return errors.New("64-bit build required")
	}
	cache := filepath.Join(folder, "cache")
	if err = os.MkdirAll(cache, 0700); err != nil {
		return err
	}
	fmt.Println("flopaNX 0.7  |  Nintendo Switch\nThis downloads about 2.6 GB and builds an image file. It does not write to an SD card.")
	path := filepath.Join(folder, imageName)
	fmt.Println("Output:", path)
	if _, err := os.Lstat(path); err == nil {
		fmt.Println("Image exists. Checking it without replacing it.")
		return checkFile(path, imageSHA, imageSize)
	}
	var assets []Asset
	if err = json.Unmarshal(assetData, &assets); err != nil || len(assets) != 3 {
		return errors.New("incomplete download manifest")
	}
	paths := []string{}
	for _, a := range assets {
		if !strings.HasPrefix(a.URL, "https://") || filepath.Base(a.Name) != a.Name || int64(len(a.Chunks)) != (a.Size+chunk-1)/chunk {
			return errors.New("invalid download manifest")
		}
		local, err := download(a, cache, *offline)
		if err != nil {
			return fmt.Errorf("%s: %w", a.Name, err)
		}
		paths = append(paths, local)
	}
	f, err := os.CreateTemp(folder, "flopaNX-*.partial")
	if err != nil {
		return err
	}
	defer os.Remove(f.Name())
	defer f.Close()
	if err = f.Truncate(imageSize); err != nil {
		return err
	}
	if err = assemble(paths, f); err != nil {
		return err
	}
	if err = f.Sync(); err != nil {
		return err
	}
	if err = f.Close(); err != nil {
		return err
	}
	fmt.Println("Verifying the complete image…")
	if err = checkFile(f.Name(), imageSHA, imageSize); err != nil {
		return err
	}
	if _, err = os.Lstat(path); !os.IsNotExist(err) {
		return errors.New("output path already exists")
	}
	return os.Rename(f.Name(), path)
}
func main() {
	err := run()
	if err != nil {
		fmt.Fprintln(os.Stderr, "\nError:", err, "\nCheck free space and connection. Run again to resume verified chunks.")
	} else {
		fmt.Println("SHA-256 verified:", imageSHA, "\nReady. Flash the .img to a separate 16 GB or larger card. Flashing erases the entire selected card.")
	}
	if runtime.GOOS == "windows" && len(os.Args) == 1 {
		fmt.Println("Press Enter to close.")
		fmt.Scanln()
	}
	if err != nil {
		os.Exit(1)
	}
}
