const fs = require('fs');
const path = require('path');
const { createCanvas } = require('canvas');

const sizes = [72, 96, 128, 144, 152, 192, 384, 512];
const iconsDir = path.join(__dirname, 'public', 'icons');

if (!fs.existsSync(iconsDir)) {
  fs.mkdirSync(iconsDir, { recursive: true });
}

sizes.forEach(size => {
  const canvas = createCanvas(size, size);
  const ctx = canvas.getContext('2d');

  // Background
  ctx.fillStyle = '#E8B44D';
  ctx.beginPath();
  ctx.roundRect(0, 0, size, size, size * 0.1875);
  ctx.fill();

  // Inner square
  const innerMargin = size * 0.125;
  const innerSize = size - innerMargin * 2;
  ctx.strokeStyle = '#FDFDFD';
  ctx.lineWidth = size * 0.03125;
  ctx.beginPath();
  ctx.roundRect(innerMargin, innerMargin, innerSize, innerSize, size * 0.140625);
  ctx.stroke();

  // Plus sign
  const centerX = size / 2;
  const centerY = size / 2;
  const lineLength = size * 0.25;
  const lineWidth = size * 0.046875;
  
  ctx.strokeStyle = '#FDFDFD';
  ctx.lineWidth = lineWidth;
  ctx.lineCap = 'round';

  // Horizontal line
  ctx.beginPath();
  ctx.moveTo(centerX - lineLength / 2, centerY);
  ctx.lineTo(centerX + lineLength / 2, centerY);
  ctx.stroke();

  // Vertical line
  ctx.beginPath();
  ctx.moveTo(centerX, centerY - lineLength / 2);
  ctx.lineTo(centerX, centerY + lineLength / 2);
  ctx.stroke();

  const buffer = canvas.toBuffer('image/png');
  fs.writeFileSync(path.join(iconsDir, `icon-${size}x${size}.png`), buffer);
  console.log(`Generated icon-${size}x${size}.png`);
});

console.log('All icons generated!');