@echo off

REM set emulator model
set model=RedmiWatch4

REM Check if the directory exists
if not exist "%HOMEDRIVE%%HOMEPATH%\.vela" (
    echo Directory %HOMEDRIVE%%HOMEPATH%\.vela does not exist. Creating it...
    mkdir "%HOMEDRIVE%%HOMEPATH%\.vela"
    echo Directory created: %HOMEDRIVE%%HOMEPATH%\.vela
) else (
    echo Directory %HOMEDRIVE%%HOMEPATH%\.vela already exists.
)

copy "%cd%\.vela\%model%.ini" "%HOMEDRIVE%%HOMEPATH%\.vela\%model%.ini" /Y

set ANDROID_AVD_HOME=%cd%\avd
set ANDROID_EMULATOR_HOME=%cd%
emulator\emulator -vela -avd %model% -show-kernel -network-user-mode-options hostfwd=tcp:127.0.0.1:2512-10.0.2.15:101    -qemu -device virtio-snd,bus=virtio-mmio-bus.2 -allow-host-audio -semihosting