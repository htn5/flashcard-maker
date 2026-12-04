import { SUPPORTED_FORMATS_LABEL } from "../lib/files";

/** Full-screen hint shown while a file is dragged over the page. */
export default function DropOverlay() {
  return (
    <div className="drop-overlay" role="presentation">
      <div className="drop-overlay-box">
        <strong>Drop to open</strong>
        <span>{SUPPORTED_FORMATS_LABEL}</span>
        <span>Your selections will be kept</span>
      </div>
    </div>
  );
}
