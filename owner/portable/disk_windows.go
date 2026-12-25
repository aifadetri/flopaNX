package main

import (
	"fmt"
	"golang.org/x/sys/windows"
	"os"
	"os/exec"
	"path/filepath"
)

// Read only storage metadata. Neither user input nor the password enters PowerShell.
const query = `
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$items = @(foreach ($v in (Get-Volume | Where-Object FileSystemLabel -eq 'FLOPAOS')) {
    if (!$v.DriveLetter) { throw 'Assign a drive letter to FLOPAOS first.' }
    $p = Get-Partition -DriveLetter $v.DriveLetter
    $d = Get-Disk -Number $p.DiskNumber
    $q = Get-Partition -DiskNumber $p.DiskNumber -PartitionNumber 2
    [pscustomobject]@{
        Drive = [string]$v.DriveLetter
        Disk = [int]$d.Number
        Serial = [string]$d.UniqueId
        Volume = [string]$v.UniqueId
        Bus = [string]$d.BusType
        Unsafe = [bool]($d.IsBoot -or $d.IsSystem -or $d.IsReadOnly -or $p.IsReadOnly -or $d.IsOffline)
        Style = [string]$d.PartitionStyle
        FS = [string]$v.FileSystem
        Free = [long]$v.SizeRemaining
        Part = [int]$p.PartitionNumber
        Size = [long]$p.Size
        LinuxType = [int]$q.CimInstanceProperties['MbrType'].Value
    }
})
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
ConvertTo-Json -Compress -InputObject $items
`

func discover() (card, error) {
	sys, err := windows.GetSystemDirectory()
	if err != nil {
		return card{}, err
	}
	cmd := exec.Command(filepath.Join(sys, "WindowsPowerShell", "v1.0", "powershell.exe"), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", query)
	cmd.Stderr = os.Stderr
	out, err := cmd.Output()
	if err != nil {
		return card{}, fmt.Errorf("could not verify both partitions using Windows Storage. Use a card reader and check Disk Management: %w", err)
	}
	return windowsCard(out)
}

func publish(src, dst string) error {
	a, err := windows.UTF16PtrFromString(src)
	if err != nil {
		return err
	}
	b, err := windows.UTF16PtrFromString(dst)
	if err != nil {
		return err
	}
	return windows.MoveFileEx(a, b, windows.MOVEFILE_WRITE_THROUGH)
}
