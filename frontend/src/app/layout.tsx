import './globals.css';
import type { Metadata } from 'next';
import { AppShell } from '../components/AppShell';

export const metadata: Metadata = {
  title: 'LEGAL AI WORLD — Hệ thống Trợ lý Tra cứu Pháp luật Thông minh 3D',
  description:
    'LEGAL AI ASSISTANT — Tra cứu pháp luật thông minh, tìm kiếm chính xác, trích dẫn có kiểm chứng. Thế giới 3D tương tác RAG, Multi-Agent & Citation Validator.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-screen antialiased bg-[#050E22] text-slate-100">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
