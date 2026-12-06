/**
 * Client-side SVG -> High-DPI PNG and standalone PDF 1.4 exporter.
 * Works completely offline with zero external dependencies.
 */

function svgToCanvas(svgElement, scale = 2) {
  return new Promise((resolve, reject) => {
    try {
      const clone = svgElement.cloneNode(true);
      const width = Number(svgElement.getAttribute("width")) || svgElement.viewBox.baseVal.width || 1100;
      const height = Number(svgElement.getAttribute("height")) || svgElement.viewBox.baseVal.height || 800;

      clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
      clone.setAttribute("width", String(width));
      clone.setAttribute("height", String(height));

      const serializer = new XMLSerializer();
      const svgString = serializer.serializeToString(clone);
      const svgBlob = new Blob([svgString], { type: "image/svg+xml;charset=utf-8" });
      const url = URL.createObjectURL(svgBlob);

      const img = new Image();
      img.onload = () => {
        const canvas = document.createElement("canvas");
        canvas.width = Math.round(width * scale);
        canvas.height = Math.round(height * scale);
        const ctx = canvas.getContext("2d");
        ctx.fillStyle = "#f8fafc";
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.scale(scale, scale);
        ctx.drawImage(img, 0, 0, width, height);
        URL.revokeObjectURL(url);
        resolve({ canvas, width, height });
      };
      img.onerror = (err) => {
        URL.revokeObjectURL(url);
        reject(err);
      };
      img.src = url;
    } catch (err) {
      reject(err);
    }
  });
}

function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function downloadRoadmapAsPng(svgElement, filename = "skillpath-roadmap.png") {
  const { canvas } = await svgToCanvas(svgElement, 2);
  canvas.toBlob((blob) => {
    if (blob) triggerDownload(blob, filename);
  }, "image/png");
}

export async function downloadRoadmapAsPdf(svgElement, filename = "skillpath-roadmap.pdf") {
  const { canvas } = await svgToCanvas(svgElement, 2);
  const imgW = canvas.width;
  const imgH = canvas.height;
  const dataUrl = canvas.toDataURL("image/jpeg", 0.94);
  const base64 = dataUrl.split(",")[1];
  const raw = atob(base64);
  const imgBytes = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i += 1) {
    imgBytes[i] = raw.charCodeAt(i);
  }

  // Fit diagram cleanly onto a landscape or portrait PDF page (72pt per inch, ~842pt max width)
  const pageW = 842;
  const margin = 24;
  const drawW = pageW - margin * 2;
  const drawH = (imgH / imgW) * drawW;
  const pageH = Math.max(595, Math.ceil(drawH + margin * 2));

  const encoder = new TextEncoder();
  const chunks = [];
  const offsets = [0];
  let byteLen = 0;

  const pushStr = (s) => {
    const b = encoder.encode(s);
    chunks.push(b);
    byteLen += b.length;
  };
  const pushBytes = (b) => {
    chunks.push(b);
    byteLen += b.length;
  };

  pushStr("%PDF-1.4\n%\xE2\xE3\xCF\xD3\n");

  const startObj = (id) => {
    offsets[id] = byteLen;
    pushStr(`${id} 0 obj\n`);
  };

  // 1: Catalog
  startObj(1);
  pushStr("<< /Type /Catalog /Pages 2 0 R >>\nendobj\n");

  // 2: Pages
  startObj(2);
  pushStr("<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n");

  // 3: Page
  startObj(3);
  pushStr(
    `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${pageW} ${pageH}] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>\nendobj\n`
  );

  // 4: Image XObject (DCTDecode JPEG)
  startObj(4);
  pushStr(
    `<< /Type /XObject /Subtype /Image /Width ${imgW} /Height ${imgH} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${imgBytes.length} >>\nstream\n`
  );
  pushBytes(imgBytes);
  pushStr("\nendstream\nendobj\n");

  // 5: Page Content Stream
  const drawY = pageH - margin - drawH;
  const contentStream = `q\n${drawW.toFixed(2)} 0 0 ${drawH.toFixed(2)} ${margin} ${drawY.toFixed(2)} cm\n/Im0 Do\nQ\n`;
  startObj(5);
  pushStr(`<< /Length ${contentStream.length} >>\nstream\n${contentStream}endstream\nendobj\n`);

  const xrefPos = byteLen;
  pushStr("xref\n0 6\n0000000000 65535 f \n");
  for (let id = 1; id <= 5; id += 1) {
    pushStr(`${String(offsets[id]).padStart(10, "0")} 00000 n \n`);
  }
  pushStr(`trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xrefPos}\n%%EOF`);

  const pdfBlob = new Blob(chunks, { type: "application/pdf" });
  triggerDownload(pdfBlob, filename);
}
