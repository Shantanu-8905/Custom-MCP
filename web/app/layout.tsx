import type { Metadata } from "next";
import { Geist } from "next/font/google";
import { applySavedSettings } from "./settings";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "My Assistant",
  description: "An AI assistant with its own MCP tools for places, flights, shopping, videos, calendar and email",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geistSans.variable} antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: applySavedSettings }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
