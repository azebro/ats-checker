import type { Metadata } from "next";
import { Sora, Source_Serif_4 } from "next/font/google";

import "@/app/globals.css";

const sans = Sora({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap"
});

const display = Source_Serif_4({
  subsets: ["latin"],
  variable: "--font-display",
  display: "swap"
});

export const metadata: Metadata = {
  metadataBase: new URL("https://ats-checker.local"),
  title: {
    default: "ATS CV Validator",
    template: "%s | ATS CV Validator"
  },
  description:
    "Validate CVs for ATS compatibility, understand score dimensions, and review UK and European market guidance.",
  applicationName: "ATS CV Validator"
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className={`${sans.variable} ${display.variable} min-h-screen antialiased`}>
        <div className="mx-auto min-h-screen max-w-7xl px-4 py-6 sm:px-6 lg:px-8">{children}</div>
      </body>
    </html>
  );
}