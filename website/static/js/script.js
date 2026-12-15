// Drawing, sending and receiving messages on the website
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

canvas.addEventListener("pointerdown", (e) => {
    isDrawing = true;
    canvas.setPointerCapture(e.pointerId);
    line.beginPath();
    line.moveTo(e.offsetX, e.offsetY);
    currentLine = [[e.offsetX, e.offsetY]];
});

canvas.addEventListener("pointermove", (e) => {
    if (!isDrawing)
        return;

    line.lineTo(e.offsetX, e.offsetY);
    line.stroke();

    // Add point to current stroke
    currentLine.push([e.offsetX, e.offsetY]);
});

canvas.addEventListener("pointerup", (e) => {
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
const ERASER_WIDTH = 30;
const PI_SCREEN = [255, 255, 255]


// converting Hex Colors to RGB
function HextoRGB(hex) {
    const x = parseInt(hex.slice(1), 16);
    return [(x >> 16) & 255, (x >> 8) & 255, x & 255];
}

function packageDrawing(){
    return{
        type: "drawing",
        value: {
            lines: drawingLines.map(function (stroke){
                        return stroke.map(function (point){
                            return [
                                Math.round(point[0] / PITFT_SCALE), // point x
                                Math.round(point[1] / PITFT_SCALE)  // point y
                            ];
                        });
                    }),
            colors: drawingColors.map(function (c){
                        if (c === "eraser"){
                            return PI_SCREEN; // if erased, everything is white
                        }
                        return HextoRGB(c); // converting to RBG
                    }),
            widths: drawingWidths.map(function (w){
                        let px = w;
                        if (w === "eraser"){
                            px = ERASER_WIDTH;
                        }
                        return Math.max(1, Math.round(px / PITFT_SCALE));
                    })
        }
    }
}

// setting up the send button
const sendButton = document.getElementById('send-btn');

async function sendDrawing() {
    if (drawingLines.length === 0) {
        console.log("Nothing to send");
        return;
    }

    try {
        const response = await fetch("/drawing", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(packageDrawing())
        });
        if (response.ok) {
            console.log("Drawing sent");
        } else {
            console.log("Drawing failed:", await response.text());
        }
    } catch (err) {
        console.log("Couldn't reach the server:", err);
    }
}

sendButton.addEventListener("click", sendDrawing);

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
let hugStart = null;

// Sends a hug to the other device
async function sendHug(seconds) {
    try{
        const response = await fetch("/hug",{
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({ type: "hug", value: seconds })
        });
        if (response.ok) {
            console.log("Hug sent, seconds:", seconds);
        }
        else {
            console.log("Hug failed:", await response.text());
        }
    } catch(err) {
        console.log("Couldn't reach the server:", err)
    }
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
    const seconds = (performance.now() - hugStart) / 1000;
    hugStart = null;
    hugBtn.classList.remove('holding');

    if (seconds >= 0.1){
        sendHug(Number(seconds.toFixed(2)));
    }
}

hugBtn.addEventListener("pointerup", endHug);
hugBtn.addEventListener("pointercancel", endHug);

// stop the phone's long-press menu from popping up on the heart
hugBtn.addEventListener("contextmenu", (e) => e.preventDefault());

// Receiving messages from PI (moods + doodles + hugs)
const mood_sent = {
    hello: "Hello",
    love: "I love you",
    miss: "I miss you",
    proud: "I'm proud of you"
};
const seen_text = { ...mood_sent, drawing: "Drawing", hug: "Hug" };   // names used in read receipts
const notificationfinder = document.getElementById('notification');
const notificationText = document.getElementById('notification-text');    // where the message words go
const notificationClose = document.getElementById('notification-close');  // the x button

const drawingPopup = document.getElementById('drawing-popup');
const drawingPopupClose = document.getElementById('drawing-popup-close');
const receivedCanvas = document.getElementById('received-canvas');
const receivedCtx = receivedCanvas.getContext('2d');

// draws a doodle on any canvas
function paintDrawing(ctx, drawing, scale){
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    drawing.lines.forEach((stroke, i) => {
        if (stroke.length === 0) return;
        ctx.strokeStyle = `rgb(${drawing.colors[i].join(",")})`;
        ctx.lineWidth = drawing.widths[i] * scale;
        ctx.beginPath();
        ctx.moveTo(stroke[0][0] * scale, stroke[0][1] * scale);
        for (const p of stroke) ctx.lineTo(p[0] * scale, p[1] * scale);
        ctx.stroke();
    });
}

function drawReceived(drawing){
    paintDrawing(receivedCtx, drawing, PITFT_SCALE);
    drawingPopup.hidden = false;
}

// -----READ RECEIPTS-----
// messages already cleared, saved in the browser so a refresh doesn't show them again
const closedMessages = JSON.parse(localStorage.getItem("closedMessages") || "[]");

function rememberClosed(msg){
    closedMessages.push(msg.time);
    localStorage.setItem("closedMessages", JSON.stringify(closedMessages));
}

// tells the pi that its message was cleared here ("love", "drawing", "hug"...)
async function sendSeen(value){
    try {
        const response = await fetch("/seen", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ value: value })
        });
        if (!response.ok) {
            console.log("Receipt failed:", await response.text());
        }
    } catch (err) {
        console.log("Couldn't reach the server:", err);
    }
}

// doodles waiting to be closed, newest on top (same as old_drawings on the piTFT)
const oldDrawings = [];

drawingPopupClose.addEventListener("click", () => {
    const closed = oldDrawings.pop();
    if (closed !== undefined) {
        rememberClosed(closed);
        sendSeen("drawing");
    }
    if (oldDrawings.length > 0) {
        drawReceived(oldDrawings[oldDrawings.length - 1].value);
    } else {
        drawingPopup.hidden = true;
    }
});

// Hug banner: stays up for as long as the hug lasted, then goes away by itself
const hugNotification = document.getElementById('hug-notification');
const MAX_HUG = 10;   // seconds, same cap as piTFT_UI.py
let hugTimer = null;

function showHug(value){
    if (typeof value !== "number") {
        console.log("Bad hug message:", value);
        return;
    }
    const seconds = Math.min(Math.max(value, 0.1), MAX_HUG);
    hugNotification.hidden = false;
    clearTimeout(hugTimer);   // a newer hug restarts the timer
    hugTimer = setTimeout(() => {
        hugNotification.hidden = true;
        sendSeen("hug");
    }, seconds * 1000);
}

// Mood lights: same system as the piTFT (old_notifications in piTFT_UI.py)
// the newest mood's button is lit, closing it goes back to the one before
const oldNotifications = [];

function updateMoodLight(){
    const latest = oldNotifications[oldNotifications.length - 1];
    // all lights off except the latest mood's
    document.querySelectorAll('.mood-btn').forEach((btn) => {
        btn.classList.toggle('lit', latest !== undefined && btn.dataset.mood === latest.value);
    });
    if (latest === undefined) {
        notificationfinder.hidden = true;
        return;
    }
    notificationText.textContent = "Message Received: " + (mood_sent[latest.value] || latest.value);
    notificationfinder.dataset.mood = latest.value;   // lets CSS color the dot to match the mood
    notificationfinder.hidden = false;
}

// read receipts in the corner, newest on top
const receiptBox = document.getElementById('receipt');
const receiptText = document.getElementById('receipt-text');
const oldReceipts = [];

function updateReceipt(){
    const latest = oldReceipts[oldReceipts.length - 1];
    receiptBox.hidden = (latest === undefined);
    if (latest !== undefined) {
        receiptText.textContent = `Recipient received "${seen_text[latest.value] || latest.value}"`;
    }
}

document.getElementById('receipt-close').addEventListener("click", () => {
    const closed = oldReceipts.pop();
    if (closed !== undefined) rememberClosed(closed);
    updateReceipt();
});

let lastId = 0;
function showNotification(msg){
    if (msg.from !== "pi") return;   //dismiss
    if (closedMessages.includes(msg.time)) return;   //already cleared
    if (msg.type === "seen"){
        oldReceipts.push(msg);
        updateReceipt();
    }
    else if (msg.type === "mood"){
        oldNotifications.push(msg);
        updateMoodLight();
    }
    else if (msg.type === "drawing"){
        oldDrawings.push(msg);
        drawReceived(msg.value);
    }
    else if (msg.type === "hug"){
        rememberClosed(msg);   // hugs clear themselves, so don't replay them on refresh
        showHug(msg.value);
    }
}

// the x in the corner closes the latest mood and tells the pi
notificationClose.addEventListener("click", () => {
    const closed = oldNotifications.pop();
    if (closed !== undefined) {
        rememberClosed(closed);
        sendSeen(closed.value);
    }
    updateMoodLight();
});

async function checkMessages(){
    try {
        const response = await fetch(`/messages?after=${lastId}`);
        const newMessages = await response.json();
        for (const msg of newMessages) {
            console.log("Got message: ", msg);
            lastId = msg.id;
            showNotification(msg);
        }
    } catch (err) {
        console.log("Couldn't check messages:", err);
    }
}

checkMessages();                    
setInterval(checkMessages, 1000); //check every 1 second

// -----DRAWING ARCHIVE-----
const archiveBtn = document.getElementById('archive-btn');
const archiveView = document.getElementById('archive-view');
const archiveCanvas = document.getElementById('archive-canvas');
const archiveCtx = archiveCanvas.getContext('2d');
const archiveCount = document.getElementById('archive-count');
const archivePrev = document.getElementById('archive-prev');
const archiveNext = document.getElementById('archive-next');
const drawingTools = document.querySelectorAll('.toolbar:not(.mood-toolbar) button, #send-btn');

let archive = []; // newest first
let archiveIndex = 0;

function showArchiveDrawing(){
    if (archive.length > 0) {
        paintDrawing(archiveCtx, archive[archiveIndex].value, PITFT_SCALE);
        archiveCount.textContent = `${archiveIndex + 1}/${archive.length}`;
    } else {
        archiveCtx.clearRect(0, 0, archiveCanvas.width, archiveCanvas.height);
        archiveCount.textContent = "No drawings yet";
    }
    archivePrev.disabled = archiveIndex === 0;
    archiveNext.disabled = archiveIndex >= archive.length - 1;
}
function setArchiveOpen(open){
    archiveView.hidden = !open;
    drawingTools.forEach((btn) => { btn.disabled = open; });
    archiveBtn.textContent = open ? "Return" : "Drawing Archive";
}

archiveBtn.addEventListener("click", async () => {
    if (!archiveView.hidden){
        setArchiveOpen(false);
        return;
    }
    try {
        const response = await fetch("/archive");
        if (!response.ok) throw new Error(`Server returned ${response.status}`);
        archive = await response.json();
        archiveIndex = 0;
        showArchiveDrawing();
        setArchiveOpen(true);
    } catch (err){
        console.log("Couldn't load archive:", err);
    }
});

archivePrev.addEventListener("click", () => { archiveIndex--; showArchiveDrawing(); });
archiveNext.addEventListener("click", () => { archiveIndex++; showArchiveDrawing(); });
