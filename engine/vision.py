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
        Optimized for latency (Critical Pitfall #4).
        """
        monitor = self.sct.monitors[1]  # Primary monitor
        sct_img = self.sct.grab(monitor)
        
        # Convert to PIL Image for fast encoding
        img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        
        buffered = BytesIO()
        # Compress slightly to save bandwidth/latency for the VLMs
        img.save(buffered, format="PNG", optimize=True)
        img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
        
        return img_str

    def get_scaling_factor(self) -> float:
        return self.scaling_factor

vision_core = VisionCore()
