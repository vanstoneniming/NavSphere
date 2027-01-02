/** @type {import('next').NextConfig} */
const nextConfig = {
  // Standalone build for Cloudflare Pages
  // Note: Most routes use 'edge' runtime which is compatible with Cloudflare
  output: 'standalone',

  // Don't fail build on ESLint warnings
  eslint: {
    ignoreDuringBuilds: true,
  },

  images: {
    domains: [
      'dash.cloudflare.com',
      'www.google.com',
      'ph-static.imgix.net',
      'app.leonardo.ai'
    ],
    remotePatterns: [
      {
        protocol: 'https',
        hostname: '**',
      },
    ],
  },
  async rewrites() {
    return [
      {
        source: '/zhixue-studio',
        destination: '/zhixue-studio.html'
      },
      {
        source: '/nav-links-check',
        destination: '/nav-links-check.html'
      },
      {
        source: '/reports/superboard2pptx',
        destination: '/reports/superboard2pptx.html'
      },
      {
        source: '/reports/game-anything',
        destination: '/reports/game-anything.html'
      },
      {
        source: '/games/contour-quest',
        destination: '/games/contour-quest.html'
      },
      {
        source: '/reports/graticule-quest',
        destination: '/reports/graticule-quest.html'
      },
      {
        source: '/games/graticule-quest',
        destination: '/games/graticule-quest.html'
      },
      {
        source: '/api/auth/:path*',
        destination: '/api/auth/:path*'
      },
      {
        source: '/auth/:path*',
        destination: '/auth/:path*'
      }
    ]
  },
  // Cloudflare Pages configuration
  experimental: {
    serverActions: {
      allowedOrigins: ['localhost', 'newkit.site']
    },
    optimizePackageImports: ['lucide-react', 'date-fns', 'lodash']
  }
}

module.exports = nextConfig
