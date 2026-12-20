package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"testing"
)

func TestBlocks(t *testing.T) {
	src := bytes.Repeat([]byte{7}, MiB)
	dst := bytes.Repeat([]byte{6}, MiB)
	encoded := make([]byte, MiB/block+block)
	encoded[1], encoded[2] = 1, 2
	encoded[MiB/block] = 9
	if err := merge(bytes.NewReader(encoded), dst, src); err != nil || dst[0] != 0 || dst[block] != 7 || dst[2*block] != 9 || dst[3*block] != 0 {
		t.Fatal("mixed block types", err)
	}
	if merge(bytes.NewReader(encoded), dst, nil) == nil {
		t.Fatal("missing source accepted")
	}
	if merge(bytes.NewReader(encoded[:len(encoded)-1]), dst, src) == nil {
		t.Fatal("short literal accepted")
	}
	encoded[1] = 7
	if merge(bytes.NewReader(encoded), dst, src) == nil {
		t.Fatal("unknown type accepted")
	}
}

type comparison struct {
	master        *os.File
	pos           int64
	scratch       []byte
	checkedPrefix bool
}

func (c *comparison) checkGap(stop int64) error {
	for c.pos < stop {
		buf := c.scratch[:min(int64(len(c.scratch)), stop-c.pos)]
		if _, err := c.master.ReadAt(buf, c.pos); err != nil {
			return err
		}
		for _, x := range buf {
			if x != 0 {
				return fmt.Errorf("missing data near %d", c.pos)
			}
		}
		c.pos += int64(len(buf))
	}
	return nil
}
func (c *comparison) WriteAt(b []byte, off int64) (int, error) {
	if off == 0 {
		if len(b) != prefixSize || c.checkedPrefix {
			return 0, fmt.Errorf("prefix length %d", len(b))
		}
		c.checkedPrefix = true
	} else {
		if off < c.pos {
			return 0, fmt.Errorf("overlap at %d", off)
		}
		if err := c.checkGap(off); err != nil {
			return 0, err
		}
		c.pos = off + int64(len(b))
	}
	n := len(b)
	for len(b) > 0 {
		buf := c.scratch[:min(len(c.scratch), len(b))]
		if _, err := c.master.ReadAt(buf, off); err != nil {
			return 0, err
		}
		if !bytes.Equal(b[:len(buf)], buf) {
			return 0, fmt.Errorf("mismatch at %d", off)
		}
		b = b[len(buf):]
		off += int64(len(buf))
	}
	return n, nil
}
func TestImage(t *testing.T) {
	base := os.Getenv("FLOPANX_TEST_DIR")
	if base == "" {
		t.Skip("set FLOPANX_TEST_DIR to compare to a master image")
	}
	f, err := os.Open(filepath.Join(base, imageName))
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	h := sha256.New()
	if n, e := io.Copy(h, f); n != imageSize || e != nil || fmt.Sprintf("%x", h.Sum(nil)) != imageSHA {
		t.Fatal("bad master", n, e)
	}
	var assets []Asset
	if err = json.Unmarshal(assetData, &assets); err != nil {
		t.Fatal(err)
	}
	inputs := []string{}
	for _, a := range assets {
		path, e := download(a, filepath.Join(base, "cache"), true)
		if e != nil {
			t.Fatal(e)
		}
		inputs = append(inputs, path)
	}
	c := &comparison{master: f, pos: prefixSize, scratch: make([]byte, MiB)}
	if err = assemble(inputs, c); err != nil {
		t.Fatal(err)
	}
	if err = c.checkGap(imageSize); err != nil || !c.checkedPrefix {
		t.Fatal("incomplete", err)
	}
	t.Log("Compared every byte of the image with the ARM64-tested master")
}
