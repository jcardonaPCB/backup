import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // etcd3 module doesnt like the nextjs bundle
  serverExternalPackages: ['etcd3', 'pino']
};

export default nextConfig;
