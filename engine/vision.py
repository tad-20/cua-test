import ctypes
import mss
import base64
from io import BytesIO
from PIL import Image

class VisionCore:
    def __init__(self):
        self.sct = mss.mss()
        # Fallback scaling factor
        self.scaling_factor = 1.0
        self._calculate_scaling_factor()

    def _calculate_scaling_factor(self):
        """
        Calculates the Windows DPI scaling factor (Critical Pitfall #1).
        This ensures that when an AI provides coordinates (which are based on physical pixels of the screenshot),
        we can translate them accurately for pywinauto which relies on scaled logical pixels.
        """
        try:
            # Query the user's system DPI
            # A standard 100% scale is 96 DPI.
            user32 = ctypes.windll.user32
            user32.SetProcessDPIAware()
            dpi = user32.GetDpiForSystem()
            self.scaling_factor = dpi / 96.0
        except Exception as e:
            print(f"Warning: Could not calculate DPI scaling factor. Using 1.0. Error: {e}")

    def capture_screen_base64(self) -> str:
        """
        Captures the primary monitor and returns it as a base64 encoded PNG.
        Optimized for latency (Critical Pitfall #4), with robust GDI fallback for cloud VMs/RDP.
        """
        img = None
        mss_err = None

        # Try MSS (high performance)
        try:
            if len(self.sct.monitors) > 1:
                monitor = self.sct.monitors[1]  # Primary monitor
            else:
                monitor = self.sct.monitors[0]  # Virtual monitor
            sct_img = self.sct.grab(monitor)
            img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        except Exception as e:
            mss_err = e

        # Fallback to GDI via PIL ImageGrab (more resilient on remote desktops/VMs)
        if img is None:
            try:
                from PIL import ImageGrab
                img = ImageGrab.grab()
            except Exception as pil_err:
                raise RuntimeError(
                    f"Screen capture failed. Both capture methods failed:\n"
                    f"  - MSS error: {mss_err}\n"
                    f"  - Pillow ImageGrab error: {pil_err}\n"
                    f"  Tip: If running on a VM via RDP, do not minimize or disconnect the RDP session, "
                    f"as Windows disables the GUI device context when no active user session is rendered."
                )

        buffered = BytesIO()
        img.save(buffered, format="PNG", optimize=True)
        img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
        
        return img_str

    def get_scaling_factor(self) -> float:
        return self.scaling_factor

vision_core = VisionCore()
