//! SupSpeedyStrap Rust Micro-Core v2.0
//! Ultra-lightweight native Windows helper (0 external crates, ~0% CPU):
//! - Multi-Instance mutex holder (2+ Roblox windows)
//! - Eco RAM trimmer (EmptyWorkingSet)
//! - Safe OS-level Anti-AFK idle detector & micro-pulse
//! - Ultra-fast Keystrokes bitmask polling (WASD + Space + Shift + Ctrl + LMB/RMB)
//! - True Click-Through Ghost Mode (WS_EX_LAYERED | WS_EX_TRANSPARENT)
//! - Foreground Roblox window detector (auto-show overlays only over Roblox)
//! - Safe Roblox window title customization
//! - Hardware Post-FX Gamma LUT (SetDeviceGammaRamp) for Zero-FPS-Loss Safe Shaders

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
    pub const MOUSEEVENTF_MOVE: u32 = 0x0001;

    pub const GWL_EXSTYLE: i32 = -20;
    pub const WS_EX_TRANSPARENT: isize = 0x00000020;
    pub const WS_EX_TOOLWINDOW: isize = 0x00000080;
    pub const WS_EX_LAYERED: isize = 0x00080000;
    pub const WS_EX_NOACTIVATE: isize = 0x08000000;
    pub const LWA_ALPHA: u32 = 0x00000002;
    pub const SWP_NOSIZE: u32 = 0x0001;
    pub const SWP_NOMOVE: u32 = 0x0002;
    pub const SWP_NOACTIVATE: u32 = 0x0010;
    pub const SWP_FRAMECHANGED: u32 = 0x0020;
    pub const HWND_TOPMOST: isize = -1;

    #[repr(C)]
    pub struct LastInputInfo {
        pub cb_size: u32,
        pub dw_time: u32,
    }

    #[repr(C)]
    #[derive(Copy, Clone)]
    pub struct MouseInput {
        pub dx: i32,
        pub dy: i32,
        pub mouse_data: u32,
        pub dw_flags: u32,
        pub time: u32,
        pub dw_extra_info: usize,
    }

    #[repr(C)]
    pub struct Input {
        pub r#type: u32,
        #[cfg(target_pointer_width = "64")]
        pub _pad: u32,
        pub mi: MouseInput,
    }

    #[link(name = "kernel32")]
    extern "system" {
        pub fn CreateMutexW(
            lp_mutex_attributes: *mut c_void,
            b_initial_owner: i32,
            lp_name: *const u16,
        ) -> *mut c_void;
        pub fn CloseHandle(h_object: *mut c_void) -> i32;
        pub fn OpenProcess(
            dw_desired_access: u32,
            b_inherit_handle: i32,
            dw_process_id: u32,
        ) -> *mut c_void;
        pub fn QueryFullProcessImageNameW(
            h_process: *mut c_void,
            dw_flags: u32,
            lp_exe_name: *mut u16,
            lpdw_size: *mut u32,
        ) -> i32;
        pub fn GetTickCount() -> u32;
    }

    #[link(name = "user32")]
    extern "system" {
        pub fn GetLastInputInfo(plii: *mut LastInputInfo) -> i32;
        pub fn SendInput(c_inputs: u32, p_inputs: *const Input, cb_size: i32) -> u32;
        pub fn GetAsyncKeyState(v_key: i32) -> i16;
        pub fn GetForegroundWindow() -> isize;
        pub fn GetWindowThreadProcessId(h_wnd: isize, lpdw_process_id: *mut u32) -> u32;
        #[cfg(target_pointer_width = "64")]
        pub fn GetWindowLongPtrW(h_wnd: isize, n_index: i32) -> isize;
        #[cfg(target_pointer_width = "64")]
        pub fn SetWindowLongPtrW(h_wnd: isize, n_index: i32, dw_new_long: isize) -> isize;
        #[cfg(target_pointer_width = "32")]
        pub fn GetWindowLongW(h_wnd: isize, n_index: i32) -> isize;
        #[cfg(target_pointer_width = "32")]
        pub fn SetWindowLongW(h_wnd: isize, n_index: i32, dw_new_long: isize) -> isize;
        pub fn SetLayeredWindowAttributes(
            h_wnd: isize,
            cr_key: u32,
            b_alpha: u8,
            dw_flags: u32,
        ) -> i32;
        pub fn SetWindowPos(
            h_wnd: isize,
            h_wnd_insert_after: isize,
            x: i32,
            y: i32,
            cx: i32,
            cy: i32,
            u_flags: u32,
        ) -> i32;
        pub fn GetDC(h_wnd: isize) -> isize;
        pub fn ReleaseDC(h_wnd: isize, h_dc: isize) -> i32;
        pub fn FindWindowW(lp_class_name: *const u16, lp_window_name: *const u16) -> isize;
        pub fn SetWindowTextW(h_wnd: isize, lp_string: *const u16) -> i32;
    }

    #[link(name = "gdi32")]
    extern "system" {
        pub fn SetDeviceGammaRamp(hdc: isize, lp_ramp: *const u16) -> i32;
    }

    #[link(name = "psapi")]
    extern "system" {
        pub fn EmptyWorkingSet(h_process: *mut c_void) -> i32;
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
pub extern "C" fn ss_core_version() -> u32 {
    200 // v2.0.0
}

#[no_mangle]
pub extern "C" fn ss_enable_multi_instance() -> i32 {
    #[cfg(windows)]
    unsafe {
        if MUTEX_HANDLE_1.load(Ordering::SeqCst) != 0 {
            return 1;
        }
        let name1 = win::to_wide("ROBLOX_singletonEvent");
        let name2 = win::to_wide("ROBLOX_singletonMutex");
        let h1 = win::CreateMutexW(std::ptr::null_mut(), 1, name1.as_ptr());
        let h2 = win::CreateMutexW(std::ptr::null_mut(), 1, name2.as_ptr());
        if !h1.is_null() {
            MUTEX_HANDLE_1.store(h1 as isize, Ordering::SeqCst);
        }
        if !h2.is_null() {
            MUTEX_HANDLE_2.store(h2 as isize, Ordering::SeqCst);
        }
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
        } else {
            0
        }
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
            mi: win::MouseInput {
                dx, dy: 0, mouse_data: 0, dw_flags: win::MOUSEEVENTF_MOVE,
                time: 0, dw_extra_info: 0,
            },
        };
        let inputs = [make_move(1), make_move(-1)];
        let sent = win::SendInput(2, inputs.as_ptr(), std::mem::size_of::<win::Input>() as i32);
        if sent == 2 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { 0 }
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
    unsafe {
        if (win::GetAsyncKeyState(vk) as u16 & 0x8000) != 0 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { let _ = vk; 0 }
}

/// Bitmask for ultra-fast Keystrokes HUD polling (1 call = all keys):
/// bit 0: W (0x57), bit 1: A (0x41), bit 2: S (0x53), bit 3: D (0x44),
/// bit 4: Space (0x20), bit 5: Shift (0x10), bit 6: Ctrl (0x11),
/// bit 7: LMB (0x01), bit 8: RMB (0x02)
#[no_mangle]
pub extern "C" fn ss_poll_keystrokes() -> u32 {
    #[cfg(windows)]
    unsafe {
        let keys: [i32; 9] = [0x57, 0x41, 0x53, 0x44, 0x20, 0x10, 0x11, 0x01, 0x02];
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

/// Toggle true Windows click-through Ghost Mode on an overlay HWND
#[no_mangle]
pub extern "C" fn ss_make_window_clickthrough(hwnd: isize, enable: i32) -> i32 {
    #[cfg(windows)]
    unsafe {
        if hwnd == 0 { return 0; }
        let mut style = win::get_ex_style(hwnd);
        style |= win::WS_EX_LAYERED | win::WS_EX_TOOLWINDOW;
        if enable != 0 {
            style |= win::WS_EX_TRANSPARENT | win::WS_EX_NOACTIVATE;
        } else {
            style &= !(win::WS_EX_TRANSPARENT | win::WS_EX_NOACTIVATE);
        }
        win::set_ex_style(hwnd, style);
        win::SetWindowPos(
            hwnd,
            win::HWND_TOPMOST,
            0, 0, 0, 0,
            win::SWP_NOMOVE | win::SWP_NOSIZE | win::SWP_NOACTIVATE | win::SWP_FRAMECHANGED,
        );
        1
    }
    #[cfg(not(windows))]
    { let _ = (hwnd, enable); 0 }
}

#[no_mangle]
pub extern "C" fn ss_set_window_alpha(hwnd: isize, alpha: u8) -> i32 {
    #[cfg(windows)]
    unsafe {
        if hwnd == 0 { return 0; }
        win::SetLayeredWindowAttributes(hwnd, 0, alpha, win::LWA_ALPHA)
    }
    #[cfg(not(windows))]
    { let _ = (hwnd, alpha); 0 }
}

/// Returns 1 if the currently focused window belongs to RobloxPlayerBeta.exe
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

/// Safely renames the Roblox window title (zero memory injection)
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

/// Hardware Post-FX Gamma LUT (Zero-FPS-loss safe shader color/contrast/gamma boost)
/// gamma: 0.6..2.2 (1.0=normal), contrast: 0.7..1.45 (1.0=normal), brightness: -0.2..0.35 (0.0=normal)
/// r_mul, g_mul, b_mul: 0.75..1.18 (1.0=normal)
#[no_mangle]
pub extern "C" fn ss_set_gamma_ramp(
    gamma: f32,
    contrast: f32,
    brightness: f32,
    r_mul: f32,
    g_mul: f32,
    b_mul: f32,
) -> i32 {
    #[cfg(windows)]
    unsafe {
        let hdc = win::GetDC(0);
        if hdc == 0 { return 0; }
        let g = gamma.clamp(0.60, 2.20);
        let c = contrast.clamp(0.75, 1.40);
        let b = brightness.clamp(-0.20, 0.35);
        let muls = [
            r_mul.clamp(0.75, 1.15),
            g_mul.clamp(0.75, 1.15),
            b_mul.clamp(0.75, 1.15),
        ];

        let mut ramp: [u16; 768] = [0; 768];
        for ch in 0..3 {
            let mul = muls[ch];
            for i in 0..256 {
                let x = (i as f32) / 255.0;
                // Apply gamma, contrast around midpoint, brightness, and channel multiplier
                let mut v = x.powf(1.0 / g);
                v = (v - 0.5) * c + 0.5 + b;
                v = (v * mul).clamp(0.0, 1.0);
                // Keep within Windows safe monotonic acceptance envelope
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

/// Instantly restores exact default Windows display gamma LUT
#[no_mangle]
pub extern "C" fn ss_reset_gamma_ramp() -> i32 {
    #[cfg(windows)]
    unsafe {
        let hdc = win::GetDC(0);
        if hdc == 0 { return 0; }
        let mut ramp: [u16; 768] = [0; 768];
        for ch in 0..3 {
            for i in 0..256 {
                ramp[ch * 256 + i] = (i as u16) * 257;
            }
        }
        let ok = win::SetDeviceGammaRamp(hdc, ramp.as_ptr());
        win::ReleaseDC(0, hdc);
        if ok != 0 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    { 0 }
}
