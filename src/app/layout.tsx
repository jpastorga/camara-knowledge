import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
  title: "CAMARA Knowledge",
  description:
    "Explorá las APIs CAMARA con respuestas verificables y recuperación híbrida.",
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="es">
      <body>{children}</body>
    </html>
  );
}
