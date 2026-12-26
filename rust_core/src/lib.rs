//! SupSpeedyStrap Rust Micro-Core
//! Ultra-lightweight native Windows helper (0 external crates, ~0% CPU):
//! - Multi-Instance mutex holder (run 2+ Roblox windows)
//! - Eco RAM trimmer (EmptyWorkingSet)
//! - Safe OS-level Anti-AFK idle detector & micro-pulse
//! - Fast key-state polling for Stage 2 Keystrokes & Hotkeys

use std::ffi::c_void;
use std::sync::atomic::{AtomicIsize, Ordering};

static MUTEX_HANDLE_1: AtomicIsize = AtomicIsize::new(0);
static MUTEX_HANDLE_2: AtomicIsize = AtomicIsize::new(0);

#[cfg(windows)]
mod win {
    use std::ffi::c_void;

    pub const PROCESS_QUERY_INFORMATION: u32 = 0x0400;
    pub const PROCESS_SET_QUOTA: u32 = 0x0100;
    pub const INPUT_MOUSE: u32 = 0;
    pub const MOUSEEVENTF_MOVE: u32 = 0x0001;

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
        // Exact WinAPI INPUT size: 40 bytes on 64-bit (4+4+32), 28 bytes on 32-bit (4+24)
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
        pub fn GetTickCount() -> u32;
    }

    #[link(name = "user32")]
    extern "system" {
        pub fn GetLastInputInfo(plii: *mut LastInputInfo) -> i32;
        pub fn SendInput(c_inputs: u32, p_inputs: *const Input, cb_size: i32) -> u32;
        pub fn GetAsyncKeyState(v_key: i32) -> i16;
    }

    #[link(name = "psapi")]
    extern "system" {
        pub fn EmptyWorkingSet(h_process: *mut c_void) -> i32;
    }

    pub fn to_wide(s: &str) -> Vec<u16> {
        s.encode_utf16().chain(std::iter::once(0)).collect()
    }
}

#[no_mangle]
pub extern "C" fn ss_core_version() -> u32 {
    100 // v1.0.0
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
        if !h1.is_null() || !h2.is_null() {
            1
        } else {
            0
        }
    }
    #[cfg(not(windows))]
    {
        0
    }
}

#[no_mangle]
pub extern "C" fn ss_disable_multi_instance() -> i32 {
    #[cfg(windows)]
    unsafe {
        let h1 = MUTEX_HANDLE_1.swap(0, Ordering::SeqCst);
        let h2 = MUTEX_HANDLE_2.swap(0, Ordering::SeqCst);
        if h1 != 0 {
            win::CloseHandle(h1 as *mut c_void);
        }
        if h2 != 0 {
            win::CloseHandle(h2 as *mut c_void);
        }
        1
    }
    #[cfg(not(windows))]
    {
        0
    }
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
            let now = win::GetTickCount();
            now.wrapping_sub(lii.dw_time)
        } else {
            0
        }
    }
    #[cfg(not(windows))]
    {
        0
    }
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
                dx,
                dy: 0,
                mouse_data: 0,
                dw_flags: win::MOUSEEVENTF_MOVE,
                time: 0,
                dw_extra_info: 0,
            },

        };
        let inputs = [make_move(1), make_move(-1)];
        let sent = win::SendInput(
            2,
            inputs.as_ptr(),
            std::mem::size_of::<win::Input>() as i32,
        );
        if sent == 2 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    {
        0
    }
}

#[no_mangle]
pub extern "C" fn ss_trim_process_ram(pid: u32) -> i32 {
    #[cfg(windows)]
    unsafe {
        let h = win::OpenProcess(
            win::PROCESS_QUERY_INFORMATION | win::PROCESS_SET_QUOTA,
            0,
            pid,
        );
        if h.is_null() {
            return 0;
        }
        let ok = win::EmptyWorkingSet(h);
        win::CloseHandle(h);
        if ok != 0 { 1 } else { 0 }
    }
    #[cfg(not(windows))]
    {
        let _ = pid;
        0
    }
}

#[no_mangle]
pub extern "C" fn ss_is_key_down(vk: i32) -> i32 {
    #[cfg(windows)]
    unsafe {
        if (win::GetAsyncKeyState(vk) as u16 & 0x8000) != 0 {
            1
        } else {
            0
        }
    }
    #[cfg(not(windows))]
    {
        let _ = vk;
        0
    }
}
