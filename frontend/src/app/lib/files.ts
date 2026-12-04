const PDF_EXTENSIONS = [".pdf"];
const CONVERTIBLE_EXTENSIONS = [".docx", ".png", ".jpg", ".jpeg"];

/** Value for the file input's `accept` attribute. */
export const ACCEPT_ATTRIBUTE = [
  ...PDF_EXTENSIONS,
  ...CONVERTIBLE_EXTENSIONS,
].join(",");

export const SUPPORTED_FORMATS_LABEL = "PDF, Word (.docx) or image";

function extensionOf(file: File): string {
  const dot = file.name.lastIndexOf(".");

  return dot === -1 ? "" : file.name.slice(dot).toLowerCase();
}

// Match on the extension: browsers often report an empty MIME type for .docx.
export function isPdf(file: File): boolean {
  return PDF_EXTENSIONS.includes(extensionOf(file));
}

export function isSupportedFile(file: File): boolean {
  return isPdf(file) || CONVERTIBLE_EXTENSIONS.includes(extensionOf(file));
}
