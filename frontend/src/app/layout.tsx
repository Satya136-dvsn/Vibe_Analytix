import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });
const jetbrainsMono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono" });

export const metadata: Metadata = {
  title: "VibeAnalytix | Codebase Understanding",
  description: "AI-powered codebase understanding, summarization, and diagramming platform.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.variable} ${jetbrainsMono.variable} antialiased min-h-screen bg-[var(--surface-bg)] text-[var(--text-primary)]`}>
        <nav className="nav">
          <div className="container nav__inner">
            <a href="/" className="nav__logo">
              <div className="nav__logo-icon">V</div>
              VibeAnalytix
            </a>
            <div className="flex items-center gap-4">
              <a href="/login" className="btn btn--ghost btn--sm">Log In</a>
              <a href="/register" className="btn btn--primary btn--sm">Sign Up</a>
            </div>
          </div>
        </nav>
        <main>{children}</main>
      </body>
    </html>
  );
}
