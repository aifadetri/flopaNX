// The Mac uses the existing setup.py. These functions support host unit tests only.
package main

import (
	"errors"
	"golang.org/x/sys/unix"
)

func discover() (card, error)       { return card{}, errors.New("use Setup.command on macOS") }
func publish(src, dst string) error { return unix.RenamexNp(src, dst, unix.RENAME_EXCL) }
