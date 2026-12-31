import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Credit Policy Hub",
  description: "Credit policy and regulatory circular search desk",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
