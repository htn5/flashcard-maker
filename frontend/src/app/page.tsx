"use client";

import dynamic from "next/dynamic";

const PdfViewer = dynamic(
  () => import("./components/PdfViewer"),
  {
    ssr: false,
    loading: () => <p>Loading PDF viewer...</p>,
  }
);

export default function Home() {
  return <PdfViewer />;
}