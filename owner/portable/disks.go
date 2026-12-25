package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"regexp"
	"strconv"
	"strings"
)

// The first partition in the published 0.7 MBR image is exactly 1 GiB.
const bootSize = 1 << 30

type block struct {
	Name, Type, Tran, Fstype, Label, UUID, Mountpoint, Parttype, Pttype, Serial string
	Number                                                                      string `json:"maj:min"`
	RM, RO                                                                      bool
	Size                                                                        uint64
	Children                                                                    []block
}

func linuxCard(out []byte) (card, error) {
	var list struct{ Blockdevices []block }
	if err := json.Unmarshal(out, &list); err != nil {
		return card{}, fmt.Errorf("cannot parse lsblk output: %w", err)
	}
	var cards []card
	for _, d := range list.Blockdevices {
		for _, p := range d.Children {
			if p.Label != label {
				continue
			}
			if p.Mountpoint == "" {
				return card{}, errors.New("open FLOPAOS in your file manager to mount it, then retry")
			}
			suffix := ""
			if strings.HasPrefix(d.Name, "mmcblk") {
				suffix = "p"
			}
			first, _ := strconv.ParseUint(p.Parttype, 0, 16)
			linux := false
			for _, q := range d.Children {
				t, _ := strconv.ParseUint(q.Parttype, 0, 16)
				if q.Mountpoint == "/" || q.Mountpoint == "/boot" || q.Mountpoint == "/boot/efi" {
					return card{}, errors.New("refusing a system disk")
				}
				if q.Name == d.Name+suffix+"2" && q.Type == "part" && t == 0x83 {
					linux = true
				}
			}
			if d.Type != "disk" || (!d.RM && d.Tran != "usb" && d.Tran != "mmc") || d.RO || p.RO ||
				d.Pttype != "dos" || p.Type != "part" || p.Name != d.Name+suffix+"1" || p.Size != bootSize ||
				first != 0xc || !linux || p.Fstype != "vfat" || p.UUID == "" || p.Number == "" ||
				!strings.HasPrefix(p.Mountpoint, "/") || p.Mountpoint == "/" {
				return card{}, errors.New("FLOPAOS is not a writable flopaNX microSD with the expected partition layout")
			}
			cards = append(cards, card{p.Mountpoint, p.Number, fmt.Sprintf("%s/%s/%s/%d", d.Name, d.Serial, p.UUID, d.Size)})
		}
	}
	return one(cards)
}

type volume struct {
	Drive, Serial, Volume, Bus, Style, FS string
	Unsafe                                bool
	Disk, Part, LinuxType                 int
	Size, Free                            uint64
}

func windowsCard(out []byte) (card, error) {
	var volumes []volume
	if err := json.Unmarshal(bytes.TrimPrefix(out, []byte{0xef, 0xbb, 0xbf}), &volumes); err != nil {
		return card{}, fmt.Errorf("cannot read Windows storage metadata: %w", err)
	}
	var cards []card
	for _, v := range volumes {
		if !regexp.MustCompile(`^[A-Z]$`).MatchString(v.Drive) || v.Volume == "" || v.Unsafe ||
			(v.Bus != "USB" && v.Bus != "SD" && v.Bus != "MMC") || v.Style != "MBR" || v.FS != "FAT32" ||
			v.Part != 1 || v.LinuxType != 0x83 || v.Size != bootSize || v.Free < 1<<20 {
			return card{}, errors.New("FLOPAOS must be a writable flopaNX card with both original partitions and at least 1 MiB free")
		}
		cards = append(cards, card{v.Drive + `:\`, fmt.Sprintf("Disk %d", v.Disk), v.Volume + "/" + v.Serial})
	}
	return one(cards)
}
