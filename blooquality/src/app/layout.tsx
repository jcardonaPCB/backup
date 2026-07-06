import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { CoreProvider } from "./providers";
import { Toaster } from "@/components/ui/sonner";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: {
    template: '%s | Blooquality',
    default: 'Blooquality'
  },
  description: 'A platform for managing the state and quality of your data',
  authors: [{name: 'Procibernética', url: 'https://procibernetica.com'}],
  // This instead of the file based favicon.ico for dealing with the light/dark theme (because the icon is not very friendly with the opposite color)
  icons: {
    icon: [
      {
        media: '(prefers-color-scheme: light)',
        url: '/images/icon-dark.png',
        href: '/images/icon-dark.png',
        type: 'image/png',
        rel: 'icon'
      },
      {
        media: '(prefers-color-scheme: dark)',
        url: '/images/icon.png',
        href: '/images/icon.png',
        type: 'image/png',
        rel: 'icon'
      }
    ]
  }
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased`}
      >
        <Toaster position={'top-right'}/>
        <CoreProvider>
          {children}
        </CoreProvider>
      </body>
    </html>
  );
}
