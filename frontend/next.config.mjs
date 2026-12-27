/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  async rewrites() {
    const apiTarget = (
      process.env.NEXT_PUBLIC_API_URL || 'https://legal-law-assistant-api.vercel.app'
    ).replace(/\/+$/, '');
    return [
      {
        source: '/backend-proxy/:path*',
        destination: `${apiTarget}/:path*`,
      },
    ];
  },
};
export default nextConfig;
