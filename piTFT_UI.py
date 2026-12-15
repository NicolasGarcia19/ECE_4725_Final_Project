# Touchscreen interface and hardware control for the piTFT side
import pygame,pigame
from pygame.locals import *
import os
from time import sleep
import time
import RPi.GPIO as GPIO
import socket 
import threading
import queue
import json



GPIO.setmode(GPIO.BCM)

archived = False

#TCP 
HOST = "127.0.0.1"
PORT =  5001
message_queue = queue.Queue()
shutdown_event = threading.Event()

WEB_HOST = "127.0.0.1"
WEB_PORT = 5003

#Colors
WHITE = (255,255,255)
BLACK = (42,42,46)         #website's soft black
RED = (255,0,0)
GREEN = (0,255,0)
BLUE = (0,0,255)
YELLOW = (255,255,0)
PURPLE = (128,0,128)
ERASER = (227,163,177)
#Pen colors, same as the website's
PEN_RED = (201,96,90)
PEN_BLUE = (74,120,181)
PEN_GREEN = (90,154,106)
PEN_PURPLE = (138,107,176)
#Mood colors, same as the website's mood buttons
MOOD_HELLO = (247,224,138)
MOOD_LOVE = (232,160,160)
MOOD_MISS = (169,198,232)
MOOD_PROUD = (168,213,176)
#Page background and whiteboard frame, same as the website's
PAGE = (245,244,242)
GRID = (228,227,225)
WOOD = (196,154,108)
WOOD_DARK = (183,142,98)
WOOD_LIGHT = (202,162,117)
CANVAS = pygame.Rect(40,40,240,160)

#touchscreen setup
os.putenv('SDL_MOUSEDRV','dummy')
os.putenv('SDL_MOUSEDEV','/dev/null')
os.putenv('DISPLAY', '')

#TCP Thread
def tcp_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    server.bind((HOST, PORT))
    server.listen(5)
    server.settimeout(1.0)
    
    print("TCP server listening...")
    

    with server:
        while not shutdown_event.is_set():
            try:
                conn, addr = server.accept()
            except socket.timeout:
                continue
            
            with conn:
                conn.settimeout(1.0)
                
                with conn.makefile('r', encoding='utf-8') as file:
                    message = file.readline().strip()

                    if message:
                        print("Recieved:", message[:80])
                        try:
                            data = json.loads(message)
                            if not isinstance(data, dict):
                                raise ValueError
                        except ValueError:
                            data = {"type":"mood", "value":message}
                        message_queue.put(data)

server_thread = threading.Thread(target=tcp_server, daemon=True)
server_thread.start()

def send_to_website(payload):
    def worker():
        try:
            with socket.create_connection((WEB_HOST, WEB_PORT), timeout=2) as c:
                c.sendall((json.dumps(payload) + "\n").encode("utf-8"))
            print("Sent to website:", payload["type"])
        except OSError as e:
            print("TCP error sending to website:", e)
    threading.Thread(target=worker, daemon=True).start()

#Read receipts: tells the website what was just cleared here
MOOD_KEYS = {"Hello": "hello", "I love you": "love", "I miss you": "miss", "I'm proud of you": "proud"}
SEEN_TEXT = {key: text for text, key in MOOD_KEYS.items()}
SEEN_TEXT["drawing"] = "Drawing"
SEEN_TEXT["hug"] = "Hug"

def send_seen(key):
    send_to_website({"type": "seen", "value": key})

#Helper functions
#Graph paper and wooden frame, only drawn once since they never change
def make_page():
    page = pygame.Surface((320,240))
    page.fill(PAGE)
    for x in range(0, 320, 28):
        pygame.draw.line(page, GRID, (x,0), (x,239))
    for y in range(0, 240, 28):
        pygame.draw.line(page, GRID, (0,y), (319,y))
    frame = CANVAS.inflate(14,14)
    pygame.draw.rect(page, WOOD, frame)
    for y in range(frame.top, frame.bottom, 12):    #wood grain
        pygame.draw.line(page, WOOD_DARK, (frame.left,y), (frame.right-1,y), 2)
        if y + 7 < frame.bottom:
            pygame.draw.line(page, WOOD_LIGHT, (frame.left,y+7), (frame.right-1,y+7))
    pygame.draw.rect(page, BLACK, frame, 2)
    pygame.draw.rect(page, BLACK, CANVAS.inflate(4,4))
    pygame.draw.rect(page, WHITE, CANVAS)
    return page.convert()

def basic_background():
    lcd.blit(page, (0,0))
    #Mood buttons
    for color, y in ((MOOD_HELLO,0), (MOOD_LOVE,65), (MOOD_MISS,128), (MOOD_PROUD,190)):
        pygame.draw.rect(lcd, color, (0,y,8,25))
        pygame.draw.rect(lcd, BLACK, (0,y,8,25), 1)
    #Boxes
    for box in ((290,210,30,30), (130,210,60,20), (130,10,60,20), (193,209,95,25)):
        pygame.draw.rect(lcd, WHITE, box)
        pygame.draw.rect(lcd, BLACK, box, 2)
    if archived:
        for box in ((40,110,20,20), (260,110,20,20)):
            pygame.draw.rect(lcd, WHITE, box)
            pygame.draw.rect(lcd, BLACK, box, 2)
    #Color select
    for color, y in ((BLACK,25), (PEN_RED,55), (PEN_BLUE,85), (PEN_GREEN,115), (PEN_PURPLE,145)):
        pygame.draw.circle(lcd, color, (304, y), 11, 0)
        pygame.draw.circle(lcd, BLACK, (304, y), 11, 2)
    pygame.draw.circle(lcd, ERASER, (304, 185), 15, 0)
    pygame.draw.circle(lcd, BLACK, (304, 185), 15, 1)
    #Width select
    pygame.draw.circle(lcd, WHITE, (240, 15), 11, 0)
    pygame.draw.circle(lcd, BLACK, (240, 15), 11, 2)
    pygame.draw.circle(lcd, BLACK, (240, 15), 2, 0)
    pygame.draw.circle(lcd, WHITE, (270, 15), 11, 0)
    pygame.draw.circle(lcd, BLACK, (270, 15), 11, 2)
    pygame.draw.circle(lcd, BLACK, (270, 15), 5, 0)
    #Text
    text_surface = eraser_text.render('Eraser', True, BLACK)
    text_rect = text_surface.get_rect(center = (304, 185))
    lcd.blit(text_surface, text_rect)
    text_surface = font_text.render('Quit', True, BLACK)
    text_rect = text_surface.get_rect(center = (305, 225))
    lcd.blit(text_surface, text_rect)
    text_surface = font_text.render('Send', True, BLACK)
    text_rect = text_surface.get_rect(center = (160, 220))
    lcd.blit(text_surface, text_rect)
    if not archived:
        text_surface = font_text.render('Drawing Archive', True, BLACK)
        text_rect = text_surface.get_rect(center = (240, 222))
        lcd.blit(text_surface, text_rect)
        text_surface = font_text.render('Clear', True, BLACK)
        text_rect = text_surface.get_rect(center = (160, 20))
        lcd.blit(text_surface, text_rect)
    if archived:
        text_surface = font_text.render('Return', True, BLACK)
        text_rect = text_surface.get_rect(center = (240, 222))
        lcd.blit(text_surface, text_rect)
        text_surface = font_text.render('Archive', True, BLACK)
        text_rect = text_surface.get_rect(center = (160, 20))
        lcd.blit(text_surface, text_rect)

        text_surface = font_text.render('\u2190', True, BLACK)
        text_rect = text_surface.get_rect(center = (50,120))
        lcd.blit(text_surface, text_rect)
        text_surface = font_text.render('\u2192', True, BLACK)
        text_rect = text_surface.get_rect(center = (270, 120))
        lcd.blit(text_surface, text_rect)

        
        number_message = f"{printed_index}/{len(archived_drawings)}"
        text_surface = font_text.render(number_message, True, BLACK)
        text_rect = text_surface.get_rect(center = (50, 15))
        lcd.blit(text_surface, text_rect)

def selected_color_highlight(color, width):
    if color == BLACK: y_val = 25
    elif color == PEN_RED: y_val = 55
    elif color == PEN_BLUE: y_val = 85
    elif color == PEN_GREEN: y_val = 115
    elif color == PEN_PURPLE: y_val = 145
    elif color == WHITE:
        y_val = 185
        pygame.draw.circle(lcd, BLACK, (304, y_val), 16, 3)
        return
    pygame.draw.circle(lcd, BLACK, (304, y_val), 14, 4)
    if width == 2:
        pygame.draw.circle(lcd, BLACK, (240, 15), 13, 2)
    elif width == 4:
        pygame.draw.circle(lcd, BLACK, (270,15), 13, 2)

def notification(message):
    pygame.draw.rect(lcd, WHITE, (10,10,300,50),0)
    pygame.draw.rect(lcd, RED, (285,10,25,25),0)
    pygame.draw.line(lcd, BLACK, (290, 15), (305, 30), 2)
    pygame.draw.line(lcd, BLACK, (305, 15), (290, 30), 2)
    pygame.draw.rect(lcd, BLACK, (10,10,300,50), 3)
    notif_message = f"Message Received: {message}"
    text_surface = banner_text.render(notif_message, True, BLACK)
    text_rect = text_surface.get_rect(center = (160, 35))
    lcd.blit(text_surface, text_rect)

#read receipt in the bottom left corner, tap it to close
def receipt_box(message):
    pygame.draw.rect(lcd, WHITE, (10,209,115,31), 0)
    pygame.draw.rect(lcd, BLACK, (10,209,115,31), 2)
    for text, y in (("Recipient received", 217), (f'"{message}"', 230)):
        text_surface = font_text.render(text, True, BLACK)
        lcd.blit(text_surface, text_surface.get_rect(center = (67, y)))

def hug_banner():
    pygame.draw.rect(lcd, WHITE, (10,10,300,50),0)
    pygame.draw.rect(lcd, BLACK, (10,10,300,50),3)
    text_surface = banner_text.render("Hug in progress", True, BLACK)
    text_rect = text_surface.get_rect(center = (152, 35))
    lcd.blit(text_surface, text_rect)
    heart = heart_text.render("\u2665", True, BLACK)
    lcd.blit(heart, heart.get_rect(midleft = (text_rect.right + 5, 35)))

def drawing_popup(d):
    pygame.draw.rect(lcd, WHITE, (10,10,300,220), 0)
    pygame.draw.rect(lcd, RED, (285,10,25,25),0)
    pygame.draw.line(lcd, BLACK, (290, 15), (305, 30), 2)
    pygame.draw.line(lcd, BLACK, (305, 15), (290, 30), 2)
    pygame.draw.rect(lcd, BLACK, (10,10,300,220), 3)

    text_surface = banner_text.render('Drawing Received', True, BLACK)
    lcd.blit(text_surface, text_surface.get_rect(center = (150,30)))

    CX, CY = 40,50
    canvas = pygame.Rect(CX, CY, 240, 160)
    pygame.draw.rect(lcd, BLACK, canvas, 1)
    lcd.set_clip(canvas)
    for line, color, width in zip(d["lines"], d["colors"], d["widths"]):
        pts = [(CX + int(p[0]), CY + int(p[1])) for p in line]
        color = tuple(int(c) for c in color)
        width = max(1, int(width))
        if len(pts) == 1:
            pygame.draw.circle(lcd, color, pts[0], max(1, width // 2))
        for i in range(1, len(pts)):
            pygame.draw.line(lcd, color, pts[i-1], pts[i], width)
    lcd.set_clip(None)

def archived_drawing(d):
    for line, color, width in zip(d["lines"], d["colors"], d["widths"]):
        pts = [(40 + int(p[0]), 40 + int(p[1])) for p in line]
        color = tuple(int(c) for c in color)
        width = max(1, int(width))
        if len(pts) == 1:
            pygame.draw.circle(lcd, color, pts[0], max(1, width // 2))
        for i in range(1, len(pts)):
            pygame.draw.line(lcd, color, pts[i-1], pts[i], width)
    lcd.set_clip(None)

current_color = BLACK
current_width = 2
current_line = []
drawing_lines = []
drawing_color = []
drawing_width = []
old_notifications = []
old_drawings = []
old_receipts = []
archived_drawings = []
archived_index = 0

hug_start = None

def current_drawing():
    lcd.set_clip(CANVAS) #keeps wide strokes off the frame
    for index, line in enumerate(drawing_lines):
        for i in range(1, len(line)):
            pygame.draw.line(lcd, drawing_color[index], (320-line[i-1][0], 240-line[i-1][1]), (320-line[i][0], 240-line[i][1]),drawing_width[index])
    for i in range(1, len(current_line)):
        pygame.draw.line(lcd, current_color, (320-current_line[i-1][0], 240-current_line[i-1][1]),(320-current_line[i][0], 240-current_line[i][1]),current_width)
    lcd.set_clip(None)

#pygame setup
pygame.init()
pitft = pigame.PiTft()
lcd = pygame.display.set_mode((320,240))
page = make_page()
#same font as the website
FONT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "Mansalva-Regular.ttf")
font_text = pygame.font.Font(FONT_FILE, 13)
eraser_text = pygame.font.Font(FONT_FILE, 9)
banner_text = pygame.font.Font(FONT_FILE, 15)
heart_text = pygame.font.Font(None, 20) #Mansalva has no heart symbol
basic_background()
selected_color_highlight(current_color, current_width)
pygame.display.update()

#GPIO setup
GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(22, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(23, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(27, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(5, GPIO.OUT, initial = GPIO.LOW)
GPIO.setup(6, GPIO.OUT, initial = GPIO.LOW)
GPIO.setup(13, GPIO.OUT, initial = GPIO.LOW) 
GPIO.setup(19, GPIO.OUT, initial = GPIO.LOW)
GPIO.setup(21, GPIO.IN, pull_up_down = GPIO.PUD_DOWN) #FSR: reads low until squeezed
GPIO.setup(26, GPIO.OUT, initial = GPIO.LOW)

def red_mood(channel):
    send_to_website({"type": "mood", "value":"love"})

def blue_mood(channel):
    send_to_website({"type": "mood", "value":"miss"})

def green_mood(channel):
    send_to_website({"type": "mood", "value":"proud"})

def yellow_mood(channel):
    send_to_website({"type": "mood", "value":"hello"})

def pressed_hug(channel):
    global hug_start
    if GPIO.input(channel):
        if hug_start is None:
            hug_start = time.monotonic()
    elif hug_start is not None:
        duration = time.monotonic() - hug_start
        hug_start = None
        if duration >= 0.1:
            send_to_website({"type": "hug", "value": round(duration,2 )})

GPIO.add_event_detect(27, GPIO.FALLING, callback=yellow_mood)
GPIO.add_event_detect(23, GPIO.FALLING, callback=red_mood)
GPIO.add_event_detect(22, GPIO.FALLING, callback=blue_mood)
GPIO.add_event_detect(17, GPIO.FALLING, callback=green_mood)
GPIO.add_event_detect(21, GPIO.BOTH, callback=pressed_hug, bouncetime = 50)

code_run = True
drawing = False
active_notification = False
active_drawing = False

motor_off_time = None
MAX_HUG = 10

while code_run:
    #ANIMATION
    pitft.update()
    
    if motor_off_time is not None and time.monotonic() >= motor_off_time:
        GPIO.output(26, GPIO.LOW)
        motor_off_time = None
        send_seen("hug")

    for event in pygame.event.get():
        if(event.type == MOUSEBUTTONDOWN):
            x,y = pygame.mouse.get_pos()
            if active_drawing:
                if (x > 10 and x < 35 and y > 205 and y < 230):
                    latest = old_drawings.pop()
                    archived_drawings.append(latest)
                    send_seen("drawing")
                    if not old_drawings:
                        active_drawing = False
                continue

            #CLOSE READ RECEIPT (touch is flipped from the display)
            if old_receipts and (x > 195 and x < 310 and y < 32):
                old_receipts.pop()
                continue

            basic_background()

            if (x > 10 and x < 35 and y > 205 and y < 230 and active_notification):
                latest = old_notifications.pop()
                send_seen(MOOD_KEYS[latest])
                if not old_notifications:
                    active_notification = False
                if latest == "Hello":
                    GPIO.output(5, GPIO.LOW)
                elif latest == "I love you":
                    GPIO.output(6, GPIO.LOW)
                elif latest == "I miss you":
                    GPIO.output(13, GPIO.LOW)
                elif latest == "I'm proud of you":
                    GPIO.output(19, GPIO.LOW)


            #DRAWING
            if (x > 40 and x < 280 and y > 40 and y < 200):
                drawing = True
                current_line = [(x,y)]
            #QUIT
            elif (x < 30 and y < 30):
                code_run = False
            #COLOR OPTIONS
            elif (x < 30 and y > 200 and y < 230):
                current_color = BLACK
            elif (x < 30 and y > 175 and y < 185):
                current_color = PEN_RED
            elif (x < 30 and y > 140 and y < 170):
                current_color = PEN_BLUE
            elif (x < 30 and y > 110 and y < 140):
                current_color = PEN_GREEN
            elif (x < 30 and y > 80 and y < 110):
                current_color = PEN_PURPLE
            elif (x < 30 and y > 40 and y < 70):
                current_color = WHITE
                current_width = 10
            #SIZE OPTIONS
            elif (x > 65 and x < 95 and y > 225):
                current_width = 2
            elif (x > 35 and x < 65 and y > 225):
                current_width = 4
            #CLEAR
            elif (x > 130 and x < 190 and y > 210 and y < 230):
                current_line = []
                drawing_lines = []
                drawing_color = []
                drawing_width = []
            #SEND
            elif (x > 130 and x < 190 and y > 10 and y < 30):
                if drawing_lines:
                    send_to_website({
                        "type": "drawing",
                        "value": {
                            "lines": [[[280 - px, 200 - py] for px, py in line]
                                      for line in drawing_lines],
                            "colors": drawing_color,
                            "widths": drawing_width
                        },
                    })
            elif (x > 32 and x < 127 and y > 6 and y < 31):
                if (len(archived_drawings) != 0 and not archived):
                    archived = True
                    archived_index = len(archived_drawings) - 1
                    printed_index = 1
                elif archived:
                    archived = False
            elif (x > 240 and x < 300 and y > 90 and y < 150):
                if archived_index + 1 < len(archived_drawings):
                    archived_index = archived_index + 1
                    printed_index = printed_index - 1
            elif (x > 20 and x < 80 and y > 90 and y < 150):
                if archived_index - 1 > -1:
                    archived_index = archived_index - 1
                    printed_index = printed_index + 1

            if (len(drawing_width) != 0):
                if len(drawing_width) > 1 and drawing_width[-1] == 10:
                    current_width = drawing_width[-2]
        elif(event.type == MOUSEBUTTONUP):
            if drawing:
                drawing = False
                drawing_lines.append(current_line)
                drawing_color.append(current_color)
                drawing_width.append(current_width)
                current_line = []
    if drawing and not archived:
        x,y = pygame.mouse.get_pos()

        if (x > 40 and x < 280 and y > 40 and y < 200):
            current_line.append((x,y))
    basic_background()
    selected_color_highlight(current_color, current_width)
    if not archived:
        current_drawing()
    if active_notification:
        latest = old_notifications[-1]
        GPIO.output(5, GPIO.LOW)
        GPIO.output(6, GPIO.LOW)
        GPIO.output(13, GPIO.LOW)
        GPIO.output(19, GPIO.LOW)
        if latest == "Hello":
            GPIO.output(5, GPIO.HIGH)
        elif latest == "I love you":
            GPIO.output(6, GPIO.HIGH)
        elif latest == "I miss you":
            GPIO.output(13, GPIO.HIGH)
        elif latest == "I'm proud of you":
            GPIO.output(19, GPIO.HIGH)
        notification(latest)
    if old_receipts:
        receipt_box(old_receipts[-1])
    if active_drawing:
        drawing_popup(old_drawings[-1])
    if motor_off_time is not None:
        hug_banner()
    if archived:
        archived_drawing(archived_drawings[archived_index])


    pygame.display.flip() 

    #MOOD DETECT
    while not message_queue.empty():
        data = message_queue.get_nowait()
        kind = data.get("type")
        value = data.get("value")
        
        if kind == "mood":
            if value == "hello":
                old_notifications.append("Hello")
            elif value == "love":
                old_notifications.append("I love you")
            elif value == "miss":
                old_notifications.append("I miss you")
            elif value == "proud":
                old_notifications.append("I'm proud of you")
            else:
                continue
            active_notification = True
        elif kind == "drawing":
            try:
                old_drawings.append({
                    "lines": value["lines"],
                    "colors": value["colors"],
                    "widths": value["widths"],
                })
                active_drawing = True
            except (KeyError, TypeError):
                print("Bad drawing message")
        elif kind == "hug":
            if isinstance(value, (int,float)) and not isinstance(value,bool):
                duration = min(max(float(value), 0.1), MAX_HUG)
                GPIO.output(26, GPIO.HIGH)
                motor_off_time = time.monotonic() + duration
            else:
                print("Bad Hug Message")
        elif kind == "seen":
            if isinstance(value, str) and value in SEEN_TEXT:
                old_receipts.append(SEEN_TEXT[value])

shutdown_event.set()
server_thread.join(timeout=2)
del(pitft)
pygame.quit()
GPIO.output(26,GPIO.LOW)
GPIO.remove_event_detect(27)
GPIO.remove_event_detect(23)
GPIO.remove_event_detect(22)
GPIO.remove_event_detect(17)
GPIO.remove_event_detect(21)
GPIO.cleanup()
