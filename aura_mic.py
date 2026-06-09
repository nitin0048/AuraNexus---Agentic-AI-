import sys
import os
import webbrowser
import requests
import pyautogui
import speech_recognition as sr
import pyttsx3
import subprocess
import time
from PyQt5.QtCore import Qt, QPoint, QPropertyAnimation, QEasingCurve, QSequentialAnimationGroup
from PyQt5.QtWidgets import QApplication, QWidget, QHBoxLayout, QLabel, QGraphicsOpacityEffect
from PyQt5.QtGui import QPixmap
import pygetwindow as gw
import screen_brightness_control as sbc

# --- CONFIGURATION ---
engine = pyttsx3.init()
engine.setProperty('rate', 190) 
FLASK_URL = "http://127.0.0.1:5000/ask"
APP_MAP = {
    "phone link": "start shell:AppsFolder\\Microsoft.YourPhone_8wekyb3d8bbwe!App",
    "whatsapp": "start whatsapp://",
    "vscode": "code",
    "visual studio": "code",
    "calculator": "calc.exe",
    "notepad": "notepad.exe",
    "github": "https://www.github.com",
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "spotify": "https://open.spotify.com",
    "chrome": "start chrome",
    "brave":"start brave",
    "Hill Climb Racing":"start Hill Climb Racing"
}

def speak(text):
    print(f"Aura: {text}")
    engine.say(text)
    engine.runAndWait()

class AuraMasterOverlay(QWidget):
    def __init__(self):
        super().__init__()
        self.old_pos = None 
        self.current_context = "google"
        
        # Window Configuration
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        self.init_ui()

    def init_ui(self):
        self.layout = QHBoxLayout()
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        self.robot_label = QLabel(self)
        
        # --- ATTRACTIVE HOVER EFFECT ---
        # Creates a circular cyan aura when you mouse over the robot
        ''''self.robot_label.setStyleSheet("""
            QLabel {
                background-color: transparent;
                border-radius: 100px; 
                border: 2px solid transparent;
            }
            QLabel:hover {
                background-color: rgba(0, 255, 204, 35); 
                border: 2px solid rgba(0, 255, 204, 120);
            }
        """)'''

        script_dir = os.path.dirname(os.path.abspath(__file__))
        image_path = os.path.join(script_dir, "aura_robot.png")
        
        if os.path.exists(image_path):
            pixmap = QPixmap(image_path)
            scaled = pixmap.scaled(250, 250, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.robot_label.setPixmap(scaled)
            self.setFixedSize(scaled.size())
        else:
            self.robot_label.setText("🤖")
            self.robot_label.setStyleSheet("font-size: 50px; color: #00FFCC;")
            self.setFixedSize(100, 100)

        self.robot_label.setCursor(Qt.SizeAllCursor)
        self.layout.addWidget(self.robot_label)
        self.setLayout(self.layout)
        self.show()

    # --- MECHANICAL BOUNCE ANIMATION ---
    def animate_click(self):
        self.click_group = QSequentialAnimationGroup(self)
        curr = self.geometry()
        
        # Shrink
        self.shrink = QPropertyAnimation(self, b"geometry")
        self.shrink.setDuration(80)
        self.shrink.setStartValue(curr)
        self.shrink.setEndValue(curr.adjusted(10, 10, -10, -10))
        self.shrink.setEasingCurve(QEasingCurve.OutQuad)
        
        # Snap Back with Bounce
        self.snap = QPropertyAnimation(self, b"geometry")
        self.snap.setDuration(120)
        self.snap.setStartValue(curr.adjusted(10, 10, -10, -10))
        self.snap.setEndValue(curr)
        self.snap.setEasingCurve(QEasingCurve.OutBack) 
        
        self.click_group.addAnimation(self.shrink)
        self.click_group.addAnimation(self.snap)
        self.click_group.start()

    # --- DRAG & CLICK LOGIC ---
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.old_pos = event.globalPos()
            self.animate_click() # Visual feedback on click
        
        elif event.button() == Qt.RightButton:
            self.animate_click()
            self.process_voice()

    def mouseMoveEvent(self, event):
        if self.old_pos is not None:
            delta = QPoint(event.globalPos() - self.old_pos)
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self.old_pos = event.globalPos()

    def mouseReleaseEvent(self, event):
        self.old_pos = None

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.animate_click()
            self.process_voice()

    # --- VOICE & PULSE LOGIC ---
    def start_pulse(self):
        self.pulse_group = QSequentialAnimationGroup(self)
        curr = self.geometry()

        self.anim1 = QPropertyAnimation(self, b"geometry")
        self.anim1.setDuration(400)
        self.anim1.setStartValue(curr)
        self.anim1.setEndValue(curr.adjusted(-5, -5, 5, 5))
        self.anim1.setEasingCurve(QEasingCurve.OutQuad)

        self.anim2 = QPropertyAnimation(self, b"geometry")
        self.anim2.setDuration(400)
        self.anim2.setStartValue(curr.adjusted(-5, -5, 5, 5))
        self.anim2.setEndValue(curr)
        self.anim2.setEasingCurve(QEasingCurve.InQuad)

        self.pulse_group.addAnimation(self.anim1)
        self.pulse_group.addAnimation(self.anim2)
        self.pulse_group.setLoopCount(-1)
        self.pulse_group.start()

    def stop_pulse(self):
        if hasattr(self, 'pulse_group'):
            self.pulse_group.stop()
            # Fixed: Reset to 200 to match your current image scale
            self.setFixedSize(200, 200) 

    def process_voice(self):
        recognizer = sr.Recognizer()
        with sr.Microphone() as source:
            print("Listening...")
            self.start_pulse() 
            try:
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = recognizer.listen(source, timeout=10, phrase_time_limit=10)
                self.stop_pulse() 
                query = recognizer.recognize_google(audio).lower()
                print(f"User: {query}")
                self.handle_logic(query)
            except Exception as e:
                self.stop_pulse()
                print(f"Error: {e}")

    def handle_logic(self, query):
        # 1. CAMERA
        
        if "open camera" in query:
            speak("Opening Windows Camera.")
            subprocess.Popen("start microsoft.windows.camera:", shell=True)
            self.current_context = "camera"
            return

        if "click" in query or "capture" in query:
            try:
                cam_windows = gw.getWindowsWithTitle('Camera')
                if cam_windows:
                    cam_win = cam_windows[0]
                    cam_win.activate() 
                    time.sleep(0.5)
                    pyautogui.press('tab')
                    time.sleep(0.1)
                    pyautogui.press('enter')
                    speak("Photo captured successfully.")
                else:
                    speak("Please open the camera first.")
            except:
                speak("I couldn't trigger the shutter.")
            return

        # --- 2. FOOLPROOF SPOTIFY LOGIC ---
        if "play" in query and "on spotify" in query:
            song_name = query.replace("play", "").replace("on spotify", "").strip()
            if song_name:
                # Stop any current global playback first
                pyautogui.press('stop') 
                time.sleep(0.2)
                
                speak(f"Changing music to {song_name} on Spotify.")
                # This launches the web player query directly
                webbrowser.open(f"https://open.spotify.com/search/{song_name}")
                
                # Give the browser tab or desktop application 5 seconds to load elements
                time.sleep(5) 
                
                try:
                    # Comprehensive window title matching (Prioritizes Desktop App then Browser Web Player)
                    spotify_titles = ['Spotify', 'Spotify Free', 'Spotify Premium', 'Chrome', 'Edge', 'Brave']
                    target_win = None
                    
                    for title in spotify_titles:
                        wins = gw.getWindowsWithTitle(title)
                        if wins:
                            # Verify if it's a browser, that it's actually hosting Spotify
                            if title in ['Chrome', 'Edge', 'Brave'] and "spotify" not in wins[0].title.lower():
                                continue
                            target_win = wins[0]
                            break
                    
                    if target_win:
                        # 1. Bring window to absolute front
                        target_win.activate()
                        time.sleep(0.5)
                        
                        # 2. Maximize the window to enforce standard layout scaling metrics
                        if not target_win.isMaximized:
                            target_win.maximize()
                            time.sleep(0.5)
                        
                        # 3. Calculate target coordinates relative to normalized maximized grid boundaries
                        # On Spotify's search interface, the first major track result lands here:
                        click_x = target_win.left + int(target_win.width * 0.35)
                        click_y = target_win.top + int(target_win.height * 0.42)
                        
                        # 4. Safe Execution: Click, wait, and apply a keyboard layout bypass fallback
                        pyautogui.click(click_x, click_y)
                        time.sleep(0.3)
                        
                        # If the click landed on the row but missed the explicit play graphic, 
                        # pressing 'Enter' on a focused row forces playback initialized state.
                        pyautogui.press('enter')
                        
                except Exception as e:
                    print(f"Spotify Switch Error: {e}")
            return

        # 3. GLOBAL MEDIA CONTROLS ---
        if "pause" in query or "stop music" in query or "stop video" in query:
            # 'playpause' is a global toggle. If music is playing, it stops it.
            pyautogui.press('playpause')
            speak("Paused.")
            return

        if "resume" in query or "start music" in query or "play music" in query:
            pyautogui.press('playpause')
            speak("Resuming playback.")
            return

        # 4. VOLUME
        if "volume up" in query or "increase volume" in query:
            for _ in range(5): pyautogui.press('volumeup')
            speak("Increasing volume.")
            return

        if "volume down" in query or "decrease volume" in query:
            for _ in range(5): pyautogui.press('volumedown')
            speak("Decreasing volume.")
            return

        # 5. APP OPENING
        for app, cmd in APP_MAP.items():
            if f"open {app}" in query:
                speak(f"Opening {app} right now.")
                if cmd.startswith("http"):
                    webbrowser.open(cmd)
                    self.current_context = "youtube" if "youtube" in app else "google"
                else:
                    subprocess.Popen(cmd, shell=True)
                return

        
        # --- 6. SMART SEARCHING (GOOGLE & YOUTUBE) ---
        if "search for" in query or "search" in query:
            # Clean up the command structure
            search_query = query.replace("search for", "").replace("search", "").strip()
            
            # 1. YOUTUBE DIRECT ROUTING
            if "on youtube" in search_query or "in youtube" in search_query:
                # Strip out the target platform text to get just the clean topic
                topic = search_query.replace("on youtube", "").replace("in youtube", "").strip()
                speak(f"Searching YouTube for {topic}")
                webbrowser.open(f"https://www.youtube.com/results?search_query={topic}")
                self.current_context = "youtube"
                
            # 2. GOOGLE DIRECT ROUTING (Explicitly requested)
            elif "on google" in search_query or "in google" in search_query:
                topic = search_query.replace("on google", "").replace("in google", "").strip()
                speak(f"Searching Google for {topic}")
                webbrowser.open(f"https://www.google.com/search?q={topic}")
                self.current_context = "google"
                
            # 3. FALLBACK DEFAULT (If you just say "Search for [topic]", it defaults to Google or active context)
            else:
                if self.current_context == "youtube":
                    speak(f"Searching YouTube for {search_query}")
                    webbrowser.open(f"https://www.youtube.com/results?search_query={search_query}")
                else:
                    speak(f"Searching Google for {search_query}")
                    webbrowser.open(f"https://www.google.com/search?q={search_query}")
            return

        # 7. BACKEND AI (Fallback - ALWAYS KEEP THIS LAST)
        try:
            res = requests.post(FLASK_URL, json={"question": query}, timeout=10)
            ans = res.json().get("answer", "")
            if ans:
                speak(ans)
            else:
                speak("I'm sorry, I don't have an answer for that.")
        except:
            speak("The Aura brain is offline. Please check your Flask server.")

        # --- 8. FILE MANAGEMENT LOGIC ---
        
        # A. Open File Explorer (General)
        if "open files" in query or "open file explorer" in query:
            speak("Opening File Explorer.")
            subprocess.Popen("explorer.exe")
            return

        # B. Create a New File (e.g., "create file notes.txt")
        if "create file" in query:
            filename = query.replace("create file", "").strip()
            if not filename:
                speak("What should I name the file?")
                return
            
            try:
                # Creates the file in your Documents folder by default
                path = os.path.join(os.path.expanduser("~"), "Documents", filename)
                with open(path, "w") as f:
                    f.write("") # Create empty file
                speak(f"Created {filename} in your Documents folder.")
                # Optional: Open it immediately
                os.startfile(path)
            except Exception as e:
                speak(f"I couldn't create the file because {e}")
            return

        # C. Open a Specific File (e.g., "open file project.py")
        if "open file" in query:
            filename = query.replace("open file", "").strip()
            if filename:
                speak(f"Searching for and opening {filename}.")
                # This search command looks in your Documents folder
                path = os.path.join(os.path.expanduser("~"), "Documents", filename)
                
                if os.path.exists(path):
                    os.startfile(path)
                else:
                    speak(f"I couldn't find {filename} in your Documents folder.")
            return
        
        # --- 10. SCROLLING LOGIC ---
        # --- FIXED SCROLLING LOGIC ---
        if "scroll down" in query or "scroll up" in query:
            direction = -800 if "down" in query else 800
            speak(f"Scrolling {'down' if direction < 0 else 'up'}.")
            
            # Step 1: Find the browser
            target_apps = ['YouTube', 'Google Chrome', 'Microsoft Edge', 'Firefox']
            target_win = None
            for app in target_apps:
                wins = gw.getWindowsWithTitle(app)
                if wins:
                    target_win = wins[0]
                    break
            
            if target_win:
                target_win.activate() # Bring browser to front
                time.sleep(0.3)       # Small delay to let Windows switch focus
                pyautogui.scroll(direction)
            else:
                speak("I can't find an open browser to scroll.")
            return

        # --- FIXED PLAY LOGIC (Youtube/Spotify) ---
        if "play video" in query or "play song" in query:
            speak("Attempting to play.")
            
            # Step 1: Ensure the browser/app is in front
            target_apps = ['YouTube', 'Spotify', 'Chrome', 'Edge']
            target_win = None
            for app in target_apps:
                wins = gw.getWindowsWithTitle(app)
                if wins:
                    target_win = wins[0]
                    break
            
            if target_win:
                target_win.activate()
                time.sleep(0.5)
                
                # Step 2: Click the center of the window (instead of the whole screen)
                # This is more accurate for different resolutions
                win_center_x = target_win.left + (target_win.width // 2)
                win_center_y = target_win.top + (target_win.height // 2)
                
                pyautogui.click(win_center_x, win_center_y)
                pyautogui.press('enter') # Backup in case click didn't trigger
            else:
                speak("Please open YouTube or Spotify first.")
            return
        
        # --- PHONE LINK: CALL LOGIC ---
        # --- 1. DEFINE YOUR STATIC CONTACTS (Top of handle_logic or class) ---
        # Format: "voice_nickname": "Exact Name in Phone Link"
        MY_CONTACTS = {
            "sanskar": "Sanskar Dabane",
            "athrav": "Athrav Pawar",
            "nikhil": "Nikhil Chendres", 
            "home": "Home"
        }

        # --- 2. UPDATED CALL-ONLY LOGIC ---
        # --- DIRECT CALL PROTOCOL (BYPASSES MESSAGES) ---
        # --- STAGE 5: HARDWARE/SOFTWARE BRIDGE (CALLING) ---
        # --- FIXED CALL-ONLY LOGIC (2026 UPDATE) ---
        # --- FIXED CALL-ONLY LOGIC (2026 UPDATE) ---
        if "call" in query:
            spoken_name = query.replace("call", "").strip()
            actual_name = MY_CONTACTS.get(spoken_name.lower(), spoken_name)
            
            if actual_name:
                speak(f"Opening Dialer for {actual_name}")
                
                # 1. Open Phone Link directly
                os.system("start ms-phone:")
                time.sleep(2.5) # Give it extra time to load the interface
                
                # 2. Use the NEW 2026 Shortcut to jump to Calls tab
                pyautogui.hotkey('ctrl', '2') 
                time.sleep(1) 
                
                # 3. Use 'Tab' or 'Ctrl + F' to ensure the search bar is active
                # In the new update, Ctrl+1, 2, 3 usually focus the tab but not the search
                pyautogui.press('tab') 
                time.sleep(0.5)
                
                # 4. Type the name and dial
                pyautogui.write(actual_name, interval=0.15)
                time.sleep(1.5)
                
                # Enter to select the contact, Enter to start the call
                pyautogui.press('enter')
                time.sleep(0.8)
                pyautogui.press('enter')
            else:
                speak("Who should I call?")
            return
            
        # --- BRIGHTNESS CONTROL LOGIC ---
        if "brightness" in query:
            try:
                # Get current brightness level
                current_brightness = sbc.get_brightness()[0]
                
                if "increase" in query or "gain" in query or "up" in query:
                    new_brightness = min(100, current_brightness + 20)
                    sbc.set_brightness(new_brightness)
                    speak(f"Increasing brightness to {new_brightness} percent.")
                    
                elif "reduce" in query or "decrease" in query or "down" in query:
                    new_brightness = max(0, current_brightness - 20)
                    sbc.set_brightness(new_brightness)
                    speak(f"Reducing brightness to {new_brightness} percent.")
                
                elif "set" in query:
                    # Logic to extract a specific number if you say "Set brightness to 50"
                    words = query.split()
                    for word in words:
                        if word.isdigit():
                            level = int(word)
                            sbc.set_brightness(level)
                            speak(f"Setting brightness to {level} percent.")
                            break
                return
            except Exception as e:
                print(f"Brightness Error: {e}")
                speak("I couldn't adjust the brightness. Check if your monitor supports it.")

            # --- NEW: BACK TO HOME SCREEN LOGIC ---
        if "go to home" in query or "show desktop" in query or "minimize all" in query:
            speak("Going back to the home screen.")
            # Simulates Windows Key + D to minimize all windows and show desktop
            pyautogui.hotkey('win', 'd')
            return
        
        # --- NEW: CLOSE CURRENT WINDOW LOGIC ---
        if "close window" in query or "close current application" in query or "close this app" in query:
            speak("Closing the active window.")
            pyautogui.hotkey('alt', 'f4')
            return
        
        # --- NEW: DYNAMIC WEBSITE OPENING PROTOCOL ---
        if "open website" in query or "go to website" in query or "open" in query and (".com" in query or ".in" in query or ".org" in query or ".net" in query):
            # Clean the query to isolate just the website name
            clean_site = query.replace("open website", "").replace("go to website", "").replace("open", "").strip()
            
            # Remove spaces if speech recognition added any (e.g., "google .com" -> "google.com")
            clean_site = clean_site.replace(" ", "")
            
            # Ensure it has the proper protocol prefix so Windows recognizes it as a URL
            if not clean_site.startswith("http://") and not clean_site.startswith("https://"):
                url = f"https://{clean_site}"
            else:
                url = clean_site

            try:
                speak(f"Navigating to {clean_site} on your default browser.")
                webbrowser.open(url)
                
                # Dynamically update context based on what you opened
                if "youtube" in clean_site:
                    self.current_context = "youtube"
                else:
                    self.current_context = "google"
                    
            except Exception as e:
                speak("I encountered an issue opening that address.")
                print(f"URL Open Error: {e}")
            return
        
        # --- NEW: SYSTEM POWER & SESSION CONTROLS ---
        
        # 1. LOCK LAPTOP
        if "lock laptop" in query or "lock computer" in query or "lock screen" in query:
            speak("Locking your workstation.")
            import ctypes
            ctypes.windll.user32.LockWorkStation()
            return

        # 2. SLEEP LAPTOP
        if "put laptop to sleep" in query or "system sleep" in query or "go to sleep" in query:
            speak("Putting the laptop to sleep now.")
            time.sleep(1) # Give the AI time to finish speaking
            # Command invokes the Windows power manager to suspend system activity
            os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
            return

        # 3. RESTART LAPTOP
        if "restart laptop" in query or "reboot computer" in query:
            speak("Alert. System is restarting in 10 seconds. Save your work.")
            # /r = restart, /t 10 = 10 second delay countdown
            os.system("shutdown /r /t 10")
            return

        # 4. SHUT DOWN LAPTOP
        if "shutdown laptop" in query or "turn off computer" in query:
            speak("Alert. System is shutting down in 10 seconds. Goodbye.")
            # /s = shutdown, /t 10 = 10 second delay countdown
            os.system("shutdown /s /t 10")
            return
            
        # 5. CANCEL SHUTDOWN/RESTART (Safety Net)
        if "cancel shutdown" in query or "abort restart" in query:
            # /a aborts a planned shutdown/restart sequence within the timeout window
            os.system("shutdown /a")
            speak("System power actions have been successfully canceled.")
            return

        # --- NEW: SCREENSHOT PROTOCOL ---
        if "take screenshot" in query or "capture screen" in query or "snap screen" in query:
            try:
                import datetime
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                filename = f"Screenshot_{timestamp}.png"
                
                save_path = os.path.join(os.path.expanduser("~"), "Pictures", filename)
                
                time.sleep(0.3)
                
                screenshot = pyautogui.screenshot()
                screenshot.save(save_path)
                
                speak(f"Screenshot saved successfully to your Pictures folder.")
                os.startfile(save_path)
                
            except Exception as e:
                print(f"Screenshot Error: {e}")
                speak("I was unable to capture a screenshot.")
            return
        

if __name__ == "__main__":
    app = QApplication(sys.argv)
    aura = AuraMasterOverlay()
    sys.exit(app.exec_())