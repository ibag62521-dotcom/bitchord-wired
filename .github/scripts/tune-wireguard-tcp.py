#!/usr/bin/env python3
"""Enable receive-window autotuning in the pinned WireGuard netstack."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

MODULE = "golang.zx2c4.com/wireguard"
ANCHOR = "\tdev.notifyHandle = dev.ep.AddNotify(dev)"
TUNING = """\t// Let TCP grow its advertised receive window on high-RTT downloads.
\t// Keep existing larger defaults and cap automatic growth per connection.
\tvar receiveRange tcpip.TCPReceiveBufferSizeRangeOption
\tif err := dev.stack.TransportProtocolOption(tcp.ProtocolNumber, &receiveRange); err != nil {
\t\treturn nil, nil, fmt.Errorf("could not read TCP receive range: %v", err)
\t}
\treceiveRange.Default = max(receiveRange.Default, 256 * 1024)
\treceiveRange.Max = max(receiveRange.Max, 8 * 1024 * 1024)
\tif err := dev.stack.SetTransportProtocolOption(tcp.ProtocolNumber, &receiveRange); err != nil {
\t\treturn nil, nil, fmt.Errorf("could not set TCP receive range: %v", err)
\t}
\tautotuneReceive := tcpip.TCPModerateReceiveBufferOption(true)
\tif err := dev.stack.SetTransportProtocolOption(tcp.ProtocolNumber, &autotuneReceive); err != nil {
\t\treturn nil, nil, fmt.Errorf("could not enable TCP receive autotuning: %v", err)
\t}
"""


def main() -> None:
    module_dir = Path(sys.argv[1]).resolve(strict=True)
    patched_dir = Path(sys.argv[2]).resolve()
    downloaded = json.loads(subprocess.check_output(
        ["go", "mod", "download", "-json", MODULE], cwd=module_dir,
    ))
    subprocess.run(["go", "mod", "verify"], cwd=module_dir, check=True)

    shutil.copytree(downloaded["Dir"], patched_dir, copy_function=shutil.copyfile)
    tun_source = patched_dir / "tun" / "netstack" / "tun.go"
    original = tun_source.read_text(encoding="utf-8")
    if original.count(ANCHOR) != 1:
        raise SystemExit("WireGuard netstack changed; review the receive-window patch")
    # Detached gVisor callbacks can outlive RemoveNotify. Never close the
    # data channel under an active sender. Wake both sides before teardown.
    changes = [
        ('"syscall"', '"sync"\n\t"syscall"'),
        ('type netTun struct {', 'type netTun struct {\n\tstopOnce sync.Once\n\tdone chan struct{}'),
        ('incomingPacket: make(chan *buffer.View),', 'incomingPacket: make(chan *buffer.View),\n\t\tdone: make(chan struct{}),'),
        ('''view, ok := <-tun.incomingPacket
	if !ok {
		return 0, os.ErrClosed
	}''', '''var view *buffer.View
	select {
	case <-tun.done:
		return 0, os.ErrClosed
	case view = <-tun.incomingPacket:
	}'''),
        ('tun.incomingPacket <- view', '''select {
	case tun.incomingPacket <- view:
	case <-tun.done:
		view.Release()
	}'''),
        ('func (tun *netTun) Close() error {', '''func (tun *netTun) Close() error {
	tun.stopOnce.Do(func() {
	close(tun.done)'''),
        ('''if tun.incomingPacket != nil {
		close(tun.incomingPacket)
	}''', '})'),
    ]
    for before, after in changes:
        if original.count(before) != 1:
            raise SystemExit("WireGuard lifecycle source changed; review shutdown patch")
        original = original.replace(before, after)
    formatted = subprocess.check_output(
        ["gofmt"], input=original.replace(ANCHOR, TUNING + ANCHOR), text=True,
    )
    tun_source.write_text(formatted, encoding="utf-8")
    subprocess.run(
        ["go", "mod", "edit", "-replace", f"{MODULE}={patched_dir}"],
        cwd=module_dir,
        check=True,
    )


if __name__ == "__main__":
    main()
