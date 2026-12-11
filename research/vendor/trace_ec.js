"use strict";
const out = new File("C:\\Users\\Zolo_lenovo\\projects\\evnia-vlc-ambiglow\\captures\\ec_trace.jsonl", "a");
function hex(buf) {
  if (!buf) return null;
  const a = new Uint8Array(buf);
  return Array.from(a, (b) => b.toString(16).padStart(2, "0")).join("");
}
function log(x) { out.write(JSON.stringify(x) + "\n"); out.flush(); }
const hooked = {};
function attachExport(mod, name, decoder) {
  const key = mod.name + "!" + name;
  if (hooked[key]) return;
  const p = mod.getExportByName(name);
  if (p === null) return;
  hooked[key] = true;
  Interceptor.attach(p, {
    onEnter(args) {
      const e = {event: name, module: mod.name, tid: Process.getCurrentThreadId(), ts: Date.now(), address: p.toString()};
      try { if (decoder) decoder(e, args); } catch (err) { e.decode_error = String(err); }
      log(e);
    },
    onLeave(retval) { log({event: name + ":return", module: mod.name, value: retval.toString(), ts: Date.now()}); }
  });
  log({event: "hooked", name, module: mod.name, address: p.toString()});
}
function installForModule(mod) {
  if (Process.arch !== "ia32") return;
  try {
    if (!hooked["module:" + mod.name]) {
      hooked["module:" + mod.name] = true;
      log({event: "module", module: mod.name, path: mod.path, base: mod.base.toString(), size: mod.size});
      mod.enumerateExports().forEach((ex) => {
        const n = ex.name || "";
        if (/ec_|effect|parameter|ambiglow|color|zone|led|usb|hid|write|transfer/i.test(n))
          log({event: "candidate_export", module: mod.name, name: n, type: ex.type, address: ex.address.toString()});
      });
    }
  } catch (err) { log({event: "module_scan_error", module: mod.name, error: String(err)}); }
  const lower = mod.name.toLowerCase();
  if (lower === "eneec.dll") {
  ["Ec_Init", "Ec_WriteRegs", "Ec_ReadRegs", "Ec_Run", "Ec_ResetAndStop", "Ec_ReConnect", "Ec_Exit"].forEach((name) => {
    if (hooked[name]) return;
    const p = mod.getExportByName(name);
    if (p === null) return;
    hooked[name] = true;
    Interceptor.attach(p, {
      onEnter(args) {
        const e = {event: name, tid: Process.getCurrentThreadId(), ts: Date.now(), address: p.toString()};
        if (name === "Ec_Init") e.param = args[0].readByteArray(128);
        else if (name === "Ec_WriteRegs") {
          e.handle = args[0].toString(); e.register = args[1].toUInt32(); e.data_ptr = args[2].toString(); e.length = args[3].toInt32();
          try { e.data_hex = hex(args[2].readByteArray(Math.min(Math.max(e.length, 0), 4096))); } catch (err) { e.data_error = String(err); }
        } else if (name === "Ec_ReadRegs") {
          e.handle = args[0].toString(); e.register = args[1].toUInt32(); e.length = args[3].toInt32();
        } else if (name === "Ec_Run" || name === "Ec_ResetAndStop" || name === "Ec_ReConnect" || name === "Ec_Exit") {
          e.handle = args[0].toString();
        }
        log(e);
      },
      onLeave(retval) { log({event: name + ":return", value: retval.toString()}); }
    });
    log({event: "hooked", name, address: p.toString()});
  });
  }
  if (lower === "winusb.dll") {
    attachExport(mod, "WinUsb_ControlTransfer", (e, args) => {
      // x86 stdcall passes the eight-byte WINUSB_SETUP_PACKET by value.
      // args[1]/args[2] are its two words, NOT pointer arguments.
      const lo = args[1].toUInt32();
      const hi = args[2].toUInt32();
      e.interface_handle = args[0].toString();
      e.request_type = lo & 0xff;
      e.request = (lo >>> 8) & 0xff;
      e.value = (lo >>> 16) & 0xffff;
      e.index = hi & 0xffff;
      e.setup_length = (hi >>> 16) & 0xffff;
      e.buffer_ptr = args[3].toString();
      e.buffer_length = args[4].toUInt32();
      e.transferred_ptr = args[5].toString();
      if ((e.request_type & 0x80) === 0 && e.buffer_length > 0 && e.buffer_length <= 4096) {
        try { e.buffer_hex = hex(args[3].readByteArray(e.buffer_length)); }
        catch (err) { e.buffer_error = String(err); }
      }
    });
  }
  if (lower === "hid.dll") {
    ["HidD_SetFeature", "HidD_SetOutputReport"].forEach((name) => attachExport(mod, name, (e, args) => {
      e.device = args[0].toString(); e.report = args[1].readByteArray(64); e.length = args[2].toUInt32();
    }));
  }
}
Process.attachModuleObserver({onAdded(mod) { installForModule(mod); }});
Process.enumerateModules().forEach(installForModule);
log({event: "agent_ready", pid: Process.id, arch: Process.arch});
