//! SupSpeedyStrap Rust Micro-Core v4.0
//! Zero external crates, ultra-fast native Windows helper:
//! - Multi-Instance mutex holder (2+ Roblox windows)
//! - Eco RAM trimmer (EmptyWorkingSet)
//! - Safe OS-level Anti-AFK idle detector & micro-pulse
//! - Keystrokes bitmask polling (W A S D Space Shift Ctrl LMB RMB Q E)
//! - Per-pixel anti-aliased Alpha Layered Window renderer (UpdateLayeredWindow)
//! - True Click-Through Ghost Mode (WS_EX_LAYERED | WS_EX_TRANSPARENT)
//! - Foreground Roblox window detector + window title setter + exact move/resize
//! - Hardware Post-FX Gamma LUT (SetDeviceGammaRamp)
//! - Safe OS-level Macro / Autoclicker / Wallhop SendInput (keys + mouse buttons + mouse move)
//! - Native Win32 ICMP ping (IcmpSendEcho) to actual Roblox server IP

use std::ffi::c_void;
use std::sync::atomic::{AtomicIsize, Ordering};

static MUTEX_HANDLE_1: AtomicIsize = AtomicIsize::new(0);
static MUTEX_HANDLE_2: AtomicIsize = AtomicIsize::new(0);

#[cfg(windows)]
mod win {
    use std::ffi::c_void;

    pub const PROCESS_QUERY_INFORMATION: u32 = 0x0400;
    pub const PROCESS_QUERY_LIMITED_INFORMATION: u32 = 0x1000;
    pub const PROCESS_SET_QUOTA: u32 = 0x0100;

    pub const INPUT_MOUSE: u32 = 0;
    pub const INPUT_KEYBOARD: u32 = 1;
    pub const MOUSEEVENTF_MOVE: u32 = 0x0001;
    pub const MOUSEEVENTF_LEFTDOWN: u32 = 0x0002;
    pub const MOUSEEVENTF_LEFTUP: u32 = 0x0004;
    pub const MOUSEEVENTF_RIGHTDOWN: u32 = 0x0008;
    pub const MOUSEEVENTF_RIGHTUP: u32 = 0x0010;
    pub const MOUSEEVENTF_MIDDLEDOWN: u32 = 0x0020;
    pub const MOUSEEVENTF_MIDDLEUP: u32 = 0x0040;
    pub const KEYEVENTF_KEYUP: u32 = 0x0002;

    pub const GWL_EXSTYLE: i32 = -20;
    pub const WS_EX_TRANSPARENT: isize = 0x00000020;
    pub const WS_EX_TOOLWINDOW: isize = 0x00000080;
    pub const WS_EX_LAYERED: isize = 0x00080000;
    pub const WS_EX_NOACTIVATE: isize = 0x08000000;
    pub const LWA_ALPHA: u32 = 0x00000002;
    pub const ULW_ALPHA: u32 = 0x00000002;
    pub const AC_SRC_OVER: u8 = 0x00;
    pub const AC_SRC_ALPHA: u8 = 0x01;
    pub const DIB_RGB_COLORS: u32 = 0;
    pub const BI_RGB: u32 = 0;

    pub const SWP_NOSIZE: u32 = 0x0001;
    pub const SWP_NOMOVE: u32 = 0x0002;
    pub const SWP_NOZORDER: u32 = 0x0004;
    pub const SWP_NOACTIVATE: u32 = 0x0010;
    pub const SWP_FRAMECHANGED: u32 = 0x0020;
    pub const HWND_TOPMOST: isize = -1;

    pub const SM_CXSCREEN: i32 = 0;
    pub const SM_CYSCREEN: i32 = 1;

    #[repr(C)]
    pub struct Point { pub x: i32, pub y: i32 }

    #[repr(C)]
    pub struct Size { pub cx: i32, pub cy: i32 }

    #[repr(C)]
    pub struct BlendFunction {
        pub blend_op: u8,
        pub blend_flags: u8,
        pub source_constant_alpha: u8,
        pub alpha_format: u8,
    }

    #[repr(C)]
    pub struct BitmapInfoHeader {
        pub bi_size: u32,
        pub bi_width: i32,
        pub bi_height: i32,
        pub bi_planes: u16,
        pub bi_bit_count: u16,
        pub bi_compression: u32,
        pub bi_size_image: u32,
        pub bi_x_pels_per_meter: i32,
        pub bi_y_pels_per_meter: i32,
        pub bi_clr_used: u32,
        pub bi_clr_important: u32,
    }

    #[repr(C)]
    pub struct LastInputInfo { pub cb_size: u32, pub dw_time: u32 }

    #[repr(C)]
    #[derive(Copy, Clone)]
    pub struct MouseInput {
        pub dx: i32, pub dy: i32, pub mouse_data: u32,
        pub dw_flags: u32, pub time: u32, pub dw_extra_info: usize,
    }

    #[repr(C)]
    #[derive(Copy, Clone)]
    pub struct KeybdInput {
        pub w_vk: u16, pub w_scan: u16, pub dw_flags: u32,
        pub time: u32, pub dw_extra_info: usize,
    }

    #[repr(C)]
    #[derive(Copy, Clone)]
    pub union InputUnion { pub mi: MouseInput, pub ki: KeybdInput }

    #[repr(C)]
    pub struct Input {
        pub r#type: u32,
        #[cfg(target_pointer_width = "64")]
        pub _pad: u32,
        pub u: InputUnion,
    }

    #[repr(C)]
    pub struct IcmpEchoReply {
        pub address: u32,
        pub status: u32,
        pub round_trip_time: u32,
        pub data_size: u16,
        pub reserved: u16,
        pub data: *mut c_void,
        pub ttl: u8,
        pub tos: u8,
        pub flags: u8,
        pub options_size: u8,
        pub options_data: *mut u8,
    }

    #[link(name = "kernel32")]
    extern "system" {
        pub fn CreateMutexW(lp_mutex_attributes: *mut c_void, b_initial_owner: i32, lp_name: *const u16) -> *mut c_void;
        pub fn CloseHandle(h_object: *mut c_void) -> i32;
        pub fn OpenProcess(dw_desired_access: u32, b_inherit_handle: i32, dw_process_id: u32) -> *mut c_void;
        pub fn QueryFullProcessImageNameW(h_process: *mut c_void, dw_flags: u32, lp_exe_name: *mut u16, lpdw_size: *mut u32) -> i32;
        pub fn GetTickCount() -> u32;
    }

    #[link(name = "user32")]
    extern "system" {
        pub fn GetLastInputInfo(plii: *mut LastInputInfo) -> i32;
        pub fn SendInput(c_inputs: u32, p_inputs: *const Input, cb_size: i32) -> u32;
        pub fn GetAsyncKeyState(v_key: i32) -> i16;
        pub fn GetForegroundWindow() -> isize;
        pub fn GetWindowThreadProcessId(h_wnd: isize, lpdw_process_id: *mut u32) -> u32;
        pub fn GetSystemMetrics(n_index: i32) -> i32;
        #[cfg(target_pointer_width = "64")]
        pub fn GetWindowLongPtrW(h_wnd: isize, n_index: i32) -> isize;
        #[cfg(target_pointer_width = "64")]
        pub fn SetWindowLongPtrW(h_wnd: isize, n_index: i32, dw_new_long: isize) -> isize;
        #[cfg(target_pointer_width = "32")]
        pub fn GetWindowLongW(h_wnd: isize, n_index: i32) -> isize;
        #[cfg(target_pointer_width = "32")]
        pub fn SetWindowLongW(h_wnd: isize, n_index: i32, dw_new_long: isize) -> isize;
        pub fn SetLayeredWindowAttributes(h_wnd: isize, cr_key: u32, b_alpha: u8, dw_flags: u32) -> i32;
        pub fn UpdateLayeredWindow(
            h_wnd: isize, hdc_dst: isize, ppt_dst: *const Point, psize: *const Size,
            hdc_src: isize, ppt_src: *const Point, cr_key: u32, pblend: *const BlendFunction, dw_flags: u32,
        ) -> i32;
        pub fn SetWindowPos(h_wnd: isize, h_wnd_insert_after: isize, x: i32, y: i32, cx: i32, cy: i32, u_flags: u32) -> i32;
        pub fn GetDC(h_wnd: isize) -> isize;
        pub fn ReleaseDC(h_wnd: isize, h_dc: isize) -> i32;
        pub fn FindWindowW(lp_class_name: *const u16, lp_window_name: *const u16) -> isize;
        pub fn SetWindowTextW(h_wnd: isize, lp_string: *const u16) -> i32;
    }

    #[link(name = "gdi32")]
    extern "system" {
        pub fn SetDeviceGammaRamp(hdc: isize, lp_ramp: *const u16) -> i32;
        pub fn CreateCompatibleDC(hdc: isize) -> isize;
        pub fn DeleteDC(hdc: isize) -> i32;
        pub fn CreateDIBSection(
            hdc: isize, lpbmi: *const BitmapInfoHeader, usage: u32,
            ppv_bits: *mut *mut c_void, h_section: *mut c_void, offset: u32,
        ) -> isize;
        pub fn SelectObject(hdc: isize, h: isize) -> isize;
        pub fn DeleteObject(ho: isize) -> i32;
    }

    #[link(name = "psapi")]
    extern "system" {
        pub fn EmptyWorkingSet(h_process: *mut c_void) -> i32;
    }

    #[link(name = "iphlpapi")]
    extern "system" {
        pub fn IcmpCreateFile() -> *mut c_void;
        pub fn IcmpCloseHandle(icmp_handle: *mut c_void) -> i32;
        pub fn IcmpSendEcho(
            icmp_handle: *mut c_void,
            destination_address: u32,
            request_data: *const c_void,
            request_size: u16,
            request_options: *const c_void,
            reply_buffer: *mut c_void,
            reply_size: u32,
            timeout: u32,
        ) -> u32;
    }

    pub fn to_wide(s: &str) -> Vec<u16> {
        s.encode_utf16().chain(std::iter::once(0)).collect()
    }

    pub unsafe fn get_ex_style(hwnd: isize) -> isize {
        #[cfg(target_pointer_width = "64")]
        { GetWindowLongPtrW(hwnd, GWL_EXSTYLE) }
        #[cfg(target_pointer_width = "32")]
        { GetWindowLongW(hwnd, GWL_EXSTYLE) }
    }

    pub unsafe fn set_ex_style(hwnd: isize, style: isize) -> isize {
        #[cfg(target_pointer_width = "64")]
        { SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style) }
        #[cfg(target_pointer_width = "32")]
        { SetWindowLongW(hwnd, GWL_EXSTYLE, style) }
    }
}

#[no_mangle]
pub extern "C" fn ss_core_version() -> u32 { 400 }

#[no_mangle]
pub extern "C" fn ss_enable_multi_instance() -> i32 {
    #[cfg(windows)]
    unsafe {
        if MUTEX_HANDLE_1.load(Ordering::SeqCst) != 0 { return 1; }
        let name1 = win::to_wide("ROBLOX_singletonEvent");
        let name2 = win::to_wide("ROBLOX_singletonMutex");
        let h1 = win::CreateMutexW(std::ptr::null_mut(), 1, name1.as_ptr());
        let h2 = win::CreateMutexW(std::ptr::null_mut(), 1, name2.as_ptr());
        if !h1.is_null() { MUTEX_HANDLE_1.store(h1 as isize, Ordering::SeqCst); }
        if !h2.is_null() { MUTEX_HANDLE_2.store(h2 as isize, Ordering::SeqCst); }
        if !h1.is_null() || !h2.is_null() { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { 0 }
}

#[no_mangle]
pub extern "C" fn ss_disable_multi_instance() -> i32 {
    #[cfg(windows)]
    unsafe {
        let h1 = MUTEX_HANDLE_1.swap(0, Ordering::SeqCst);
        let h2 = MUTEX_HANDLE_2.swap(0, Ordering::SeqCst);
        if h1 != 0 { win::CloseHandle(h1 as *mut c_void); }
        if h2 != 0 { win::CloseHandle(h2 as *mut c_void); }
        1
    }
    #[cfg(not(windows))]
    { 0 }
}

#[no_mangle]
pub extern "C" fn ss_get_idle_ms() -> u32 {
    #[cfg(windows)]
    unsafe {
        let mut lii = win::LastInputInfo {
            cb_size: std::mem::size_of::<win::LastInputInfo>() as u32,
            dw_time: 0,
        };
        if win::GetLastInputInfo(&mut lii) != 0 {
            win::GetTickCount().wrapping_sub(lii.dw_time)
        } else { 0 }
    }
    #[cfg(not(windows))]
    { 0 }
}

#[no_mangle]
pub extern "C" fn ss_send_safe_afk_pulse() -> i32 {
    #[cfg(windows)]
    unsafe {
        let make_move = |dx: i32| win::Input {
            r#type: win::INPUT_MOUSE,
            #[cfg(target_pointer_width = "64")]
            _pad: 0,
            u: win::InputUnion {
                mi: win::MouseInput {
                    dx, dy: 0, mouse_data: 0, dw_flags: win::MOUSEEVENTF_MOVE,
                    time: 0, dw_extra_info: 0,
                },
            },
        };
        let inputs = [make_move(1), make_move(-1)];
        let sent = win::SendInput(2, inputs.as_ptr(), std::mem::size_of::<win::Input>() as i32);
        if sent == 2 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { 0 }
}

/// Relative mouse movement via OS SendInput (Wallhop & camera macros)
#[no_mangle]
pub extern "C" fn ss_send_mouse_move(dx: i32, dy: i32) -> i32 {
    #[cfg(windows)]
    unsafe {
        let inp = win::Input {
            r#type: win::INPUT_MOUSE,
            #[cfg(target_pointer_width = "64")]
            _pad: 0,
            u: win::InputUnion {
                mi: win::MouseInput {
                    dx, dy, mouse_data: 0, dw_flags: win::MOUSEEVENTF_MOVE,
                    time: 0, dw_extra_info: 0,
                },
            },
        };
        if win::SendInput(1, &inp, std::mem::size_of::<win::Input>() as i32) == 1 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { let _ = (dx, dy); 0 }
}

#[no_mangle]
pub extern "C" fn ss_send_key_vk(vk: u16, is_up: i32) -> i32 {
    #[cfg(windows)]
    unsafe {
        let inp = win::Input {
            r#type: win::INPUT_KEYBOARD,
            #[cfg(target_pointer_width = "64")]
            _pad: 0,
            u: win::InputUnion {
                ki: win::KeybdInput {
                    w_vk: vk, w_scan: 0,
                    dw_flags: if is_up != 0 { win::KEYEVENTF_KEYUP } else { 0 },
                    time: 0, dw_extra_info: 0,
                },
            },
        };
        if win::SendInput(1, &inp, std::mem::size_of::<win::Input>() as i32) == 1 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { let _ = (vk, is_up); 0 }
}

#[no_mangle]
pub extern "C" fn ss_send_mouse_btn(btn: i32, is_up: i32) -> i32 {
    #[cfg(windows)]
    unsafe {
        let flags = match (btn, is_up != 0) {
            (0, false) => win::MOUSEEVENTF_LEFTDOWN,
            (0, true) => win::MOUSEEVENTF_LEFTUP,
            (1, false) => win::MOUSEEVENTF_RIGHTDOWN,
            (1, true) => win::MOUSEEVENTF_RIGHTUP,
            (2, false) => win::MOUSEEVENTF_MIDDLEDOWN,
            _ => win::MOUSEEVENTF_MIDDLEUP,
        };
        let inp = win::Input {
            r#type: win::INPUT_MOUSE,
            #[cfg(target_pointer_width = "64")]
            _pad: 0,
            u: win::InputUnion {
                mi: win::MouseInput { dx: 0, dy: 0, mouse_data: 0, dw_flags: flags, time: 0, dw_extra_info: 0 },
            },
        };
        if win::SendInput(1, &inp, std::mem::size_of::<win::Input>() as i32) == 1 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { let _ = (btn, is_up); 0 }
}

/// Native Win32 ICMP Echo ping to IPv4 address (4 octets a.b.c.d). Returns RTT in ms, or -1 on error/timeout.
#[no_mangle]
pub extern "C" fn ss_icmp_ping_ipv4(a: u8, b: u8, c: u8, d: u8, timeout_ms: u32) -> i32 {
    #[cfg(windows)]
    unsafe {
        let h = win::IcmpCreateFile();
        if h.is_null() || (h as isize) == -1 { return -1; }
        let dest_ip = u32::from_le_bytes([a, b, c, d]);
        let payload = [0x53u8; 16];
        let mut reply_buf = [0u8; 128];
        let count = win::IcmpSendEcho(
            h,
            dest_ip,
            payload.as_ptr() as *const c_void,
            payload.len() as u16,
            std::ptr::null(),
            reply_buf.as_mut_ptr() as *mut c_void,
            reply_buf.len() as u32,
            timeout_ms.clamp(200, 3000),
        );
        win::IcmpCloseHandle(h);
        if count == 0 { return -1; }
        let rep = &*(reply_buf.as_ptr() as *const win::IcmpEchoReply);
        if rep.status == 0 { rep.round_trip_time as i32 } else { -1 }
    }
    #[cfg(not(windows))]
    { let _ = (a, b, c, d, timeout_ms); -1 }
}

#[no_mangle]
pub extern "C" fn ss_trim_process_ram(pid: u32) -> i32 {
    #[cfg(windows)]
    unsafe {
        let h = win::OpenProcess(win::PROCESS_QUERY_INFORMATION | win::PROCESS_SET_QUOTA, 0, pid);
        if h.is_null() { return 0; }
        let ok = win::EmptyWorkingSet(h);
        win::CloseHandle(h);
        if ok != 0 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { let _ = pid; 0 }
}

#[no_mangle]
pub extern "C" fn ss_is_key_down(vk: i32) -> i32 {
    #[cfg(windows)]
    unsafe { if (win::GetAsyncKeyState(vk) as u16 & 0x8000) != 0 { 1 } else { 0 } }
    #[cfg(not(windows))]
    { let _ = vk; 0 }
}

#[no_mangle]
pub extern "C" fn ss_poll_keystrokes() -> u32 {
    #[cfg(windows)]
    unsafe {
        let keys: [i32; 11] = [0x57, 0x41, 0x53, 0x44, 0x20, 0x10, 0x11, 0x01, 0x02, 0x51, 0x45];
        let mut mask: u32 = 0;
        for (i, &vk) in keys.iter().enumerate() {
            if (win::GetAsyncKeyState(vk) as u16 & 0x8000) != 0 {
                mask |= 1u32 << i;
            }
        }
        mask
    }
    #[cfg(not(windows))]
    { 0 }
}

#[no_mangle]
pub extern "C" fn ss_update_layered_rgba(
    hwnd: isize, x: i32, y: i32, w: i32, h: i32, bgra_ptr: *const u8,
) -> i32 {
    #[cfg(windows)]
    unsafe {
        if hwnd == 0 || bgra_ptr.is_null() || w <= 0 || h <= 0 { return 0; }
        let style = win::get_ex_style(hwnd);
        if (style & win::WS_EX_LAYERED) == 0 {
            win::set_ex_style(hwnd, style | win::WS_EX_LAYERED | win::WS_EX_TOOLWINDOW);
        }
        let screen_dc = win::GetDC(0);
        if screen_dc == 0 { return 0; }
        let mem_dc = win::CreateCompatibleDC(screen_dc);
        if mem_dc == 0 { win::ReleaseDC(0, screen_dc); return 0; }

        let bmi = win::BitmapInfoHeader {
            bi_size: std::mem::size_of::<win::BitmapInfoHeader>() as u32,
            bi_width: w, bi_height: -h, bi_planes: 1, bi_bit_count: 32,
            bi_compression: win::BI_RGB, bi_size_image: 0,
            bi_x_pels_per_meter: 0, bi_y_pels_per_meter: 0, bi_clr_used: 0, bi_clr_important: 0,
        };
        let mut bits: *mut c_void = std::ptr::null_mut();
        let hbmp = win::CreateDIBSection(mem_dc, &bmi, win::DIB_RGB_COLORS, &mut bits, std::ptr::null_mut(), 0);
        if hbmp == 0 || bits.is_null() {
            win::DeleteDC(mem_dc);
            win::ReleaseDC(0, screen_dc);
            return 0;
        }
        std::ptr::copy_nonoverlapping(bgra_ptr, bits as *mut u8, (w as usize) * (h as usize) * 4);
        let old_obj = win::SelectObject(mem_dc, hbmp);
        let pt_dst = win::Point { x, y };
        let size = win::Size { cx: w, cy: h };
        let pt_src = win::Point { x: 0, y: 0 };
        let blend = win::BlendFunction {
            blend_op: win::AC_SRC_OVER, blend_flags: 0, source_constant_alpha: 255, alpha_format: win::AC_SRC_ALPHA,
        };
        let ok = win::UpdateLayeredWindow(hwnd, screen_dc, &pt_dst, &size, mem_dc, &pt_src, 0, &blend, win::ULW_ALPHA);
        win::SelectObject(mem_dc, old_obj);
        win::DeleteObject(hbmp);
        win::DeleteDC(mem_dc);
        win::ReleaseDC(0, screen_dc);
        if ok != 0 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { let _ = (hwnd, x, y, w, h, bgra_ptr); 0 }
}

#[no_mangle]
pub extern "C" fn ss_make_window_clickthrough(hwnd: isize, enable: i32) -> i32 {
    #[cfg(windows)]
    unsafe {
        if hwnd == 0 { return 0; }
        let mut style = win::get_ex_style(hwnd);
        style |= win::WS_EX_LAYERED | win::WS_EX_TOOLWINDOW;
        if enable != 0 { style |= win::WS_EX_TRANSPARENT | win::WS_EX_NOACTIVATE; }
        else { style &= !(win::WS_EX_TRANSPARENT | win::WS_EX_NOACTIVATE); }
        win::set_ex_style(hwnd, style);
        win::SetWindowPos(hwnd, win::HWND_TOPMOST, 0, 0, 0, 0, win::SWP_NOMOVE | win::SWP_NOSIZE | win::SWP_NOACTIVATE | win::SWP_FRAMECHANGED);
        1
    }
    #[cfg(not(windows))]
    { let _ = (hwnd, enable); 0 }
}

#[no_mangle]
pub extern "C" fn ss_set_window_alpha(hwnd: isize, alpha: u8) -> i32 {
    #[cfg(windows)]
    unsafe { if hwnd == 0 { 0 } else { win::SetLayeredWindowAttributes(hwnd, 0, alpha, win::LWA_ALPHA) } }
    #[cfg(not(windows))]
    { let _ = (hwnd, alpha); 0 }
}

#[no_mangle]
pub extern "C" fn ss_get_screen_size(out_w: *mut i32, out_h: *mut i32) -> i32 {
    #[cfg(windows)]
    unsafe {
        if !out_w.is_null() { *out_w = win::GetSystemMetrics(win::SM_CXSCREEN); }
        if !out_h.is_null() { *out_h = win::GetSystemMetrics(win::SM_CYSCREEN); }
        1
    }
    #[cfg(not(windows))]
    { let _ = (out_w, out_h); 0 }
}

#[no_mangle]
pub extern "C" fn ss_move_window_exact(hwnd: isize, x: i32, y: i32, w: i32, h: i32) -> i32 {
    #[cfg(windows)]
    unsafe {
        if hwnd == 0 { return 0; }
        win::SetWindowPos(hwnd, 0, x, y, w, h, win::SWP_NOZORDER | win::SWP_NOACTIVATE)
    }
    #[cfg(not(windows))]
    { let _ = (hwnd, x, y, w, h); 0 }
}

#[no_mangle]
pub extern "C" fn ss_get_foreground_is_roblox() -> i32 {
    #[cfg(windows)]
    unsafe {
        let fg = win::GetForegroundWindow();
        if fg == 0 { return 0; }
        let mut pid: u32 = 0;
        win::GetWindowThreadProcessId(fg, &mut pid);
        if pid == 0 { return 0; }
        let h = win::OpenProcess(win::PROCESS_QUERY_LIMITED_INFORMATION, 0, pid);
        if h.is_null() { return 0; }
        let mut buf: [u16; 512] = [0; 512];
        let mut size: u32 = buf.len() as u32;
        let ok = win::QueryFullProcessImageNameW(h, 0, buf.as_mut_ptr(), &mut size);
        win::CloseHandle(h);
        if ok == 0 || size == 0 { return 0; }
        let path = String::from_utf16_lossy(&buf[..size as usize]).to_ascii_lowercase();
        if path.ends_with("robloxplayerbeta.exe") { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { 0 }
}

#[no_mangle]
pub extern "C" fn ss_set_roblox_window_title(title_utf16: *const u16) -> i32 {
    #[cfg(windows)]
    unsafe {
        if title_utf16.is_null() { return 0; }
        let class_name = win::to_wide("WINDOWSCLIENT");
        let hwnd = win::FindWindowW(class_name.as_ptr(), std::ptr::null());
        if hwnd == 0 { return 0; }
        win::SetWindowTextW(hwnd, title_utf16)
    }
    #[cfg(not(windows))]
    { let _ = title_utf16; 0 }
}

#[no_mangle]
pub extern "C" fn ss_set_gamma_ramp(
    gamma: f32, contrast: f32, brightness: f32, r_mul: f32, g_mul: f32, b_mul: f32,
) -> i32 {
    #[cfg(windows)]
    unsafe {
        let hdc = win::GetDC(0);
        if hdc == 0 { return 0; }
        let g = gamma.clamp(0.60, 2.20);
        let c = contrast.clamp(0.75, 1.40);
        let b = brightness.clamp(-0.20, 0.35);
        let muls = [r_mul.clamp(0.75, 1.15), g_mul.clamp(0.75, 1.15), b_mul.clamp(0.75, 1.15)];
        let mut ramp: [u16; 768] = [0; 768];
        for ch in 0..3 {
            let mul = muls[ch];
            for i in 0..256 {
                let x = (i as f32) / 255.0;
                let mut v = x.powf(1.0 / g);
                v = (v - 0.5) * c + 0.5 + b;
                v = (v * mul).clamp(0.0, 1.0);
                ramp[ch * 256 + i] = (v * 65535.0) as u16;
            }
        }
        let ok = win::SetDeviceGammaRamp(hdc, ramp.as_ptr());
        win::ReleaseDC(0, hdc);
        if ok != 0 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { let _ = (gamma, contrast, brightness, r_mul, g_mul, b_mul); 0 }
}

#[no_mangle]
pub extern "C" fn ss_reset_gamma_ramp() -> i32 {
    #[cfg(windows)]
    unsafe {
        let hdc = win::GetDC(0);
        if hdc == 0 { return 0; }
        let mut ramp: [u16; 768] = [0; 768];
        for ch in 0..3 {
            for i in 0..256 { ramp[ch * 256 + i] = (i as u16) * 257; }
        }
        let ok = win::SetDeviceGammaRamp(hdc, ramp.as_ptr());
        win::ReleaseDC(0, hdc);
        if ok != 0 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { 0 }
}
