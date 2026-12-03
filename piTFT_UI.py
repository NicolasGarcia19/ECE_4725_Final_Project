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

#TCP 
HOST = "127.0.0.1"
PORT =  5001
message_queue = queue.Queue()
shutdown_event = threading.Event()

WEB_HOST = "127.0.0.1"
WEB_PORT = 5003

#Colors
WHITE = (255,255,255)
BLACK = (0,0,0)
RED = (255,0,0)
GREEN = (0,255,0)
BLUE = (0,0,255)
YELLOW = (255,255,0)
PURPLE = (128,0,128)
ERASER = (232,187,180)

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

#Helper functions
def basic_background():
    lcd.fill(WHITE)
    #Mood buttons
    pygame.draw.rect(lcd, YELLOW, (0,0,8,25))
    pygame.draw.rect(lcd, RED, (0,65,8,25))
    pygame.draw.rect(lcd, BLUE, (0,128,8,25))
    pygame.draw.rect(lcd, GREEN, (0,190,8,25))
    #Boxes
    pygame.draw.rect(lcd, BLACK, (40,40,240,160), 2)
    pygame.draw.rect(lcd, BLACK, (290,210,30,30), 2)
    pygame.draw.rect(lcd, BLACK, (130, 210, 60, 20), 2)
    pygame.draw.rect(lcd, BLACK, (130, 10, 60, 20), 2)
    #Color select
    pygame.draw.circle(lcd, BLACK, (300, 25), 11, 0)
    pygame.draw.circle(lcd, RED, (300, 55), 11, 0)
    pygame.draw.circle(lcd, BLUE, (300, 85), 11, 0)
    pygame.draw.circle(lcd, GREEN, (300, 115), 11, 0)
    pygame.draw.circle(lcd, PURPLE, (300, 145), 11, 0)
    pygame.draw.circle(lcd, ERASER, (300, 185), 15, 0)
    #Width select
    pygame.draw.circle(lcd, BLACK, (240, 15), 11, 2)
    pygame.draw.circle(lcd, BLACK, (240, 15), 2, 0)
    pygame.draw.circle(lcd, BLACK, (270, 15), 11, 2)
    pygame.draw.circle(lcd, BLACK, (270, 15), 5, 0)
    #Text
    text_surface = eraser_text.render('Eraser', True, BLACK)
    text_rect = text_surface.get_rect(center = (300, 185))
    lcd.blit(text_surface, text_rect)
    text_surface = font_text.render('Quit', True, BLACK)
    text_rect = text_surface.get_rect(center = (305, 225))
    lcd.blit(text_surface, text_rect)
    text_surface = font_text.render('Send', True, BLACK)
    text_rect = text_surface.get_rect(center = (160, 220))
    lcd.blit(text_surface, text_rect)
    text_surface = font_text.render('Clear', True, BLACK)
    text_rect = text_surface.get_rect(center = (160, 20))
    lcd.blit(text_surface, text_rect)

def selected_color_highlight(color, width):
    if color == BLACK: y_val = 25
    elif color == RED: y_val = 55
    elif color == BLUE: y_val = 85
    elif color == GREEN: y_val = 115
    elif color == PURPLE: y_val = 145
    elif color == WHITE:
        y_val = 185
        pygame.draw.circle(lcd, BLACK, (300, y_val), 15, 3)
        return
    pygame.draw.circle(lcd, BLACK, (300, y_val), 11, 3)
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
    text_surface = font_text.render(notif_message, True, BLACK)
    text_rect = text_surface.get_rect(center = (160, 35))
    lcd.blit(text_surface, text_rect)

def drawing_popup(d):
    pygame.draw.rect(lcd, WHITE, (10,10,300,220), 0)
    pygame.draw.rect(lcd, RED, (285,10,25,25),0)
    pygame.draw.line(lcd, BLACK, (290, 15), (305, 30), 2)
    pygame.draw.line(lcd, BLACK, (305, 15), (290, 30), 2)
    pygame.draw.rect(lcd, BLACK, (10,10,300,220), 3)

    text_surface = font_text.render('Drawing Received', True, BLACK)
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

current_color = BLACK
current_width = 2
current_line = []
drawing_lines = []
drawing_color = []
drawing_width = []

hug_start = None

def current_drawing():
    for index, line in enumerate(drawing_lines):
        for i in range(1, len(line)):
            pygame.draw.line(lcd, drawing_color[index], (320-line[i-1][0], 240-line[i-1][1]), (320-line[i][0], 240-line[i][1]),drawing_width[index])
    for i in range(1, len(current_line)):
        pygame.draw.line(lcd, current_color, (320-current_line[i-1][0], 240-current_line[i-1][1]),(320-current_line[i][0], 240-current_line[i][1]),current_width)


#pygame setup
pygame.init()
pitft = pigame.PiTft()
lcd = pygame.display.set_mode((320,240))
font_text = pygame.font.Font(None, 15)
eraser_text = pygame.font.Font(None, 13)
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
GPIO.setup(21, GPIO.IN, pull_up_down = GPIO.PUD_OFF)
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
active_drawing = None
notification_message = ""

motor_off_time = None
MAX_HUG = 10

while code_run:
    #ANIMATION
    pitft.update()
    
    if motor_off_time is not None and time.monotonic() >= motor_off_time:
        GPIO.output(26, GPIO.LOW)
        motor_off_time = None

    for event in pygame.event.get():
        if(event.type == MOUSEBUTTONDOWN):
            x,y = pygame.mouse.get_pos()
            if active_drawing is not None:
                if (x > 10 and x < 35 and y > 205 and y < 230):
                    active_drawing = None
                continue

            basic_background()

            if (x > 10 and x < 35 and y > 205 and y < 230 and active_notification):
                active_notification = False
                GPIO.output(5, GPIO.LOW)
                GPIO.output(6, GPIO.LOW)
                GPIO.output(13, GPIO.LOW)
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
                current_color = RED
            elif (x < 30 and y > 140 and y < 170):
                current_color = BLUE
            elif (x < 30 and y > 110 and y < 140):
                current_color = GREEN
            elif (x < 30 and y > 80 and y < 110):
                current_color = PURPLE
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
    if drawing:
        x,y = pygame.mouse.get_pos()

        if (x > 40 and x < 280 and y > 40 and y < 200):
            current_line.append((x,y))
    basic_background()
    selected_color_highlight(current_color, current_width)
    current_drawing()
    if active_notification:
        notification(notification_message)
    if active_drawing is not None:
        drawing_popup(active_drawing)
    pygame.display.flip() 

    #MOOD DETECT
    while not message_queue.empty():
        data = message_queue.get_nowait()
        kind = data.get("type")
        value = data.get("value")
        
        if kind == "mood":
            if value == "hello":
                notification_message = "Hello"
                GPIO.output(5, GPIO.HIGH)
            elif value == "love":
                notification_message = "I love you"
                GPIO.output(6, GPIO.HIGH)
            elif value == "miss":
                notification_message = "I miss you"
                GPIO.output(13, GPIO.HIGH)
            elif value == "proud":
                notification_message = "I'm proud of you"
                GPIO.output(19, GPIO.HIGH)
            else:
                continue
            active_notification = True
        elif kind == "drawing":
            try:
                active_drawing = {
                    "lines": value["lines"],
                    "colors": value["colors"],
                    "widths": value["widths"],
                }
            except (KeyError, TypeError):
                print("Bad drawing message")
        elif kind == "hug":
            if isinstance(value, (int,float)) and not isinstance(value,bool):
                duration = min(max(float(value), 0.1), MAX_HUG)
                GPIO.output(26, GPIO.HIGH)
                motor_off_time = time.monotonic() + duration
            else:
                print("Bad Hug Message")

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
