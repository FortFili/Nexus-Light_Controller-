// Launcher portatile Windows. Compilazione: go build -ldflags="-H windowsgui".
package main

import (
    "fmt"
    "os"
    "os/exec"
    "path/filepath"
    "syscall"
    "unsafe"
)

func alert(message string) {
    title, _ := syscall.UTF16PtrFromString("NEXUS Light Controller")
    body, _ := syscall.UTF16PtrFromString(message)
    syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0,
        uintptr(unsafe.Pointer(body)), uintptr(unsafe.Pointer(title)), 0x10)
}

func main() {
    exe, err := os.Executable()
    if err != nil { alert(err.Error()); return }
    root := filepath.Dir(exe)
    logDir := filepath.Join(os.Getenv("LOCALAPPDATA"), "NexusLight")
    if err = os.MkdirAll(logDir, 0700); err != nil { alert(err.Error()); return }
    logPath := filepath.Join(logDir, "avvio.log")
    file, err := os.Create(logPath)
    if err != nil { alert(err.Error()); return }
    defer file.Close()
    args := append([]string{filepath.Join(root, "main.py")}, os.Args[1:]...)
    child := exec.Command(filepath.Join(root,"runtime","pythonw.exe"), args...)
    child.Dir = root
    child.Stdout, child.Stderr = file, file
    if err = child.Run(); err != nil { alert(fmt.Sprintf("Avvio interrotto. Estrai tutta la cartella NEXUS.\n%v\nLog: %s",err,logPath)) }
}
