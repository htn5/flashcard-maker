type Props = {
  fileName: string | null;
  onFileChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
};

export default function UploadSection({ fileName, onFileChange }: Props) {
  return (
    <section className="upload-section">
      <label htmlFor="pdf-upload" className="upload-button">
        Choose PDF
      </label>
      <input
        id="pdf-upload"
        type="file"
        accept=".pdf,application/pdf"
        onChange={onFileChange}
        hidden
      />
      <span className="file-name">{fileName ?? "No document selected"}</span>
    </section>
  );
}
