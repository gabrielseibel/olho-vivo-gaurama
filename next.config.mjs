// GitHub Pages publica o site num subendereço (https://usuario.github.io/olho-vivo-gaurama/).
// O workflow define NEXT_PUBLIC_BASE_PATH automaticamente; localmente fica vazio.
const basePath = (process.env.NEXT_PUBLIC_BASE_PATH ?? '').replace(/\/$/, '');

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Site 100% estático: abre rápido no 4G e pode ser hospedado de graça.
  output: 'export',
  basePath,
  trailingSlash: true,
  images: { unoptimized: true },
  reactStrictMode: true,
  env: { NEXT_PUBLIC_BASE_PATH: basePath },
};
export default nextConfig;
