import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "My Notebook",
  description: "Local-first personal AI notebook workspace"
};

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

