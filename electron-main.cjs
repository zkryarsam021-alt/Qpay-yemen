const { app, BrowserWindow, screen, ipcMain } = require('electron');
const path = require('path');

let win;

function createWindow() {
  const primaryDisplay = screen.getPrimaryDisplay();
  const { width: screenWidth, height: screenHeight } = primaryDisplay.workAreaSize;

  // الأبعاد الافتراضية للفقاعة المصغرة
  const bubbleSize = 70;
  const expandedWidth = 340;
  const expandedHeight = 480;

  win = new BrowserWindow({
    width: bubbleSize,
    height: bubbleSize,
    x: screenWidth - expandedWidth - 20,
    y: screenHeight - expandedHeight - 20,
    alwaysOnTop: true,         // عائمة دائماً فوق كل البرامج
    frame: false,              // إزالة إطار الويندوز
    transparent: true,         // خلفية شفافة بالكامل لدعم الانحناءات والفقاعة
    backgroundColor: '#00000000', // تفادي ظهور المربع الأبيض عند التقلص
    resizable: false,          // ثبات الأبعاد
    hasShadow: false,          // الاعتماد على الظل الخارجي من Tailwind
    webPreferences: {
      nodeIntegration: true,
      contextIsolation: false,
    },
  });

  if (app.isPackaged) {
    win.loadFile(path.join(__dirname, 'dist', 'index.html'), { hash: '/pos-widget' });
  } else {
    win.loadURL('http://localhost:5173/#/pos-widget');
  }

  // 🟢 استقبال أمر التكبير والتصغير ديناميكياً عند الضغط من الواجهة
  ipcMain.on('resize-widget', (event, isExpanded) => {
    if (isExpanded) {
      win.setSize(expandedWidth, expandedHeight);
    } else {
      win.setSize(bubbleSize, bubbleSize);
    }
  });
}

app.whenReady().then(createWindow);

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});