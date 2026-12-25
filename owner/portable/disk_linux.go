package main

import (
	"fmt"
	"golang.org/x/sys/unix"
	"os/exec"
)

func discover() (card, error) {
	out, err := exec.Command("/usr/bin/lsblk", "-Jb", "-o", "NAME,TYPE,TRAN,RM,RO,FSTYPE,LABEL,UUID,MOUNTPOINT,PARTTYPE,MAJ:MIN,PTTYPE,SERIAL,SIZE").Output()
	if err != nil {
		return card{}, fmt.Errorf("cannot read disks using lsblk (util-linux): %w", err)
	}
	c, err := linuxCard(out)
	if err != nil {
		return card{}, err
	}
	var st unix.Stat_t
	if err = unix.Stat(c.Root, &st); err != nil {
		return card{}, err
	}
	if fmt.Sprintf("%d:%d", unix.Major(uint64(st.Dev)), unix.Minor(uint64(st.Dev))) != c.Disk {
		return card{}, fmt.Errorf("FLOPAOS mount changed")
	}
	var fs unix.Statfs_t
	if err = unix.Statfs(c.Root, &fs); err != nil {
		return card{}, err
	}
	if fs.Type != unix.MSDOS_SUPER_MAGIC || fs.Flags&unix.ST_RDONLY != 0 || fs.Bavail*uint64(fs.Bsize) < 1<<20 {
		return card{}, fmt.Errorf("mount FLOPAOS as writable FAT32 with 1 MiB free")
	}
	return c, nil
}

func publish(src, dst string) error {
	return unix.Renameat2(unix.AT_FDCWD, src, unix.AT_FDCWD, dst, unix.RENAME_NOREPLACE)
}
