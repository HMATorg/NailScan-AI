# NailScan-AI User Manual

## 1. Performing a Nail Screening
1. Navigate to **Screen** (`/screen`).
2. Choose **Live Camera** (recommended on mobile devices) or **Upload Photo** (drag-and-drop or file picker on desktop).
3. Center a single nail in even, indirect daylight without direct flash glare.
4. Review the preview, rotate if needed, optionally add the nail site or notes, and confirm the informed research consent checkbox.
5. Click **Submit for AI Screening**. Watch real-time backend processing stages (`VALIDATING` → `QUALITY_CHECK` → `PREPROCESSING` → `INFERENCE` → `CALIBRATING` → `EXPLAINABILITY` → `COMPLETED`).

## 2. Interpreting Your Result
- **Top Predicted Category & Calibrated Confidence:** Displays the temperature-scaled probability distribution across the 6 trained classes. High confidence is not a medical diagnosis, and `Healthy Nail` does not rule out disease.
- **Uncertain Prediction:** When confidence is below the abstention threshold, the model explicitly abstains. Retake in clearer lighting or consult a healthcare professional.
- **Grad-CAM Visual Explanation:** Switch between Overlay, Compare Slider, Side-by-Side, Heatmap, and Original modes, and adjust opacity. The heatmap is qualitative and does not prove clinical lesion localization.
- **PDF Report:** Click **Download PDF Report** to save a structured research report.

## 3. Managing History, Comparison & Privacy
- Sign in or register to view **Dashboard** (`/dashboard`), **History** (`/history`), **Compare** (`/compare`), and **Profile & Privacy** (`/profile`).
- You can permanently delete any screening (including its images, Grad-CAM maps, and PDFs) at any time, or explicitly toggle **Share for Review** if you wish an authorized research reviewer to inspect it.
