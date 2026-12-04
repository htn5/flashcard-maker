import { ACCEPT_ATTRIBUTE } from "../lib/files";

type Props = {
  fileName: string | null;
  isConverting: boolean;
  onFileChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
};

export default function UploadSection({
  fileName,
  isConverting,
  onFileChange,
}: Props) {
  return (
    <section className="upload-section">
      <label htmlFor="pdf-upload" className="upload-button">
        Choose file
      </label>
      <input
        id="pdf-upload"
        type="file"
        accept={ACCEPT_ATTRIBUTE}
        onChange={onFileChange}
        hidden
      />
      <span className="file-name" aria-live="polite">
        {isConverting
          ? `Converting ${fileName ?? "file"}...`
          : fileName ?? "No document selected"}
      </span>
    </section>
  );
}
