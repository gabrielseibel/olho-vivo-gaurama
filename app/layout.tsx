import type { Metadata, Viewport } from 'next';
import '@fontsource-variable/plus-jakarta-sans';
import './globals.css';

export const metadata: Metadata = {
  title: 'Olho Vivo Gaurama: os gastos da prefeitura em linguagem simples',
  description: 'Quanto a Prefeitura de Gaurama/RS gastou, com quem, o que foi comprado sem licitação e avisos automáticos para conferir. Dados oficiais, atualizados todo dia.',
  openGraph: { title: 'Olho Vivo Gaurama', description: 'Os gastos da prefeitura de Gaurama/RS em linguagem simples.', locale: 'pt_BR', type: 'website' },
};

export const viewport: Viewport = { width: 'device-width', initialScale: 1, viewportFit: 'cover', themeColor: '#F8FAFC' };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>{children}</body>
    </html>
  );
}
