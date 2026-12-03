// Find the canvas on the page and get its 2D drawing tool (the "context")
const canvas = document.getElementById('doodle-canvas');
const line = canvas.getContext('2d');

// initial drawing setup, subject to change
line.lineWidth = 6;             
line.lineCap = 'round';
line.lineJoin = 'round';
line.strokeStyle = '#2a2a2e';   

let isDrawing = false;

// Remember every stroke
let drawingLines = []
let drawingColors = []
let drawingWidths = []
let currentLine = []

canvas.addEventListener("mousedown", (e) => {
    isDrawing = true;
    line.beginPath();
    line.moveTo(e.offsetX, e.offsetY);
    currentLine = [[e.offsetX, e.offsetY]];
});

canvas.addEventListener("mousemove", (e) => {
    if (!isDrawing)
        return;

    line.lineTo(e.offsetX, e.offsetY);
    line.stroke();

    // Add point to current stroke
    currentLine.push([e.offsetX, e.offsetY]);
});

canvas.addEventListener("mouseup", (e) => {
    isDrawing = false;

    // Save finished stroke
    if (currentLine.length > 0) {
        drawingLines.push(currentLine);
        drawingColors.push(isErasing ? "eraser" : penColor);
        drawingWidths.push(isErasing ? "eraser" : penSize)
    }
    currentLine = [];
});

// tool buttons
const clearBtn = document.getElementById('clear-btn');
const eraserBtn = document.getElementById('eraser-btn');
let isErasing = false;
let penColor = '#2a2a2e';
let penSize = 6;

// Go back to drawing with the current pen color and size (eraser off)
function usePen() {
    isErasing = false;
    line.globalCompositeOperation = 'source-over';
    line.strokeStyle = penColor;
    line.lineWidth = penSize;
    eraserBtn.classList.remove('active');
    canvas.classList.remove('erasing');
}

// Clear
clearBtn.addEventListener("click", () => {
    line.clearRect(0, 0, canvas.width, canvas.height);
    drawingLines = [];
    drawingColors = [];
    drawingWidths = [];
});

// Eraser
eraserBtn.addEventListener("click", () => {
    if (isErasing) {
        usePen();
        return;
    }
    isErasing = true;
    line.globalCompositeOperation = 'destination-out';
    line.lineWidth = 30;
    eraserBtn.classList.add('active');   // pressed-in look
    canvas.classList.add('erasing');     // flipped-pencil cursor
});

// Marker colors
document.querySelectorAll('.swatch').forEach((btn) => {
    btn.addEventListener("click", () => {
        document.querySelectorAll('.swatch').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        penColor = btn.dataset.color;
        usePen();
    });
});

// Pen sizes
document.querySelectorAll('.size-btn').forEach((btn) => {
    btn.addEventListener("click", () => {
        document.querySelectorAll('.size-btn').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        penSize = Number(btn.dataset.size);
        usePen();
    });
});

// -----DOODLE SHARING-----
// sends to the pi + shrinks to size of piTFT

const PITFT_SCALE = 3;

// converting Hex Colors to RGB
function HextoRGB(hex) {
    const x = parseInt(hex.slice(1), 16);
    return [(x >> 16) & 255, (x >> 8) && 255, x & 255];
}

function packageDrawing(){
    return{
        type: "drawing",
        value: {
            lines:
            colors: 
            widths:
        }
    }
}




// -----MOOD SHARING-----
// sends to the pi
async function sendMood(mood) {
    const response = await fetch("/led/on", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mood: mood })
    });
}
// hooking up
const helloBtn = document.querySelector('.mood-btn[data-mood="hello"]');
helloBtn.addEventListener("click", () => {
    sendMood("hello");
});
const missBtn = document.querySelector('.mood-btn[data-mood="miss"]');
missBtn.addEventListener("click", () => {
    sendMood("miss");
});
const proudBtn = document.querySelector('.mood-btn[data-mood="proud"]');
proudBtn.addEventListener("click", () => {
    sendMood("proud");
});
const loveBtn = document.querySelector('.mood-btn[data-mood="love"]');
loveBtn.addEventListener("click", () => {
    sendMood("love");
});


// haptic hug
const hugBtn = document.getElementById('hug-btn');
const MAX_HOLD_MS = 2000;   // holding this long (or longer) = max intensity
let hugStart = null;

// Sends a hug to the other device
function sendHug(intensity) {
    console.log("Hug sent, intensity:", intensity);
}

// press hug
hugBtn.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    hugStart = performance.now();
    hugBtn.classList.add('holding');
    hugBtn.setPointerCapture(e.pointerId);  // keep tracking even if the finger slides off
});

// release hug
function endHug() {
    if (hugStart === null)
        return;
    const heldFor = performance.now() - hugStart;
    hugStart = null;
    hugBtn.classList.remove('holding');

    const fraction = Math.min(heldFor / MAX_HOLD_MS, 1);    // 0 to 1, capped
    const intensity = Math.max(1, Math.ceil(fraction * 10)); // 1 to 10
    sendHug(intensity);
}

hugBtn.addEventListener("pointerup", endHug);
hugBtn.addEventListener("pointercancel", endHug);

// stop the phone's long-press menu from popping up on the heart
hugBtn.addEventListener("contextmenu", (e) => e.preventDefault());

// Receiving messages from PI
const mood_sent = {
    hello: "Hello",
    love: "I love you",
    miss: "I miss you",
    proud: "I'm proud of you"
};
const notificationfinder = document.getElementById('notification');
const notificationText = document.getElementById('notification-text');    // where the message words go
const notificationClose = document.getElementById('notification-close');  // the x button
let lastId = 0;
function showNotification(msg){
    if (msg.from !== "pi") return;   //dismiss
    if (msg.type === "mood") {
        notificationText.textContent = "Message Received: " + (mood_sent[msg.value] || msg.value);
        notificationfinder.dataset.mood = msg.value;   // lets CSS color the dot to match the mood
        notificationfinder.hidden = false;
    }
}

// the x in the corner closes the banner
notificationClose.addEventListener("click", () => {
    notificationfinder.hidden = true;
});

async function checkMessages(){
    try {
        const response = await fetch(`/messages?after=${lastId}`);
        const newMessages = await response.json();
        for (const msg of newMessages) {
            console.log("Got message: ", msg);
            showNotification(msg);
            lastId = msg.id;
        }
    } catch (err) {
        console.log("Couldn't check messages:", err);
    }
}

checkMessages();                    
setInterval(checkMessages, 1000); //check every 1 second
