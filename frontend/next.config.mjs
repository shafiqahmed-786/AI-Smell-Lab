/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Set the workspace root explicitly to suppress the multiple-lockfiles warning
  // when there is an ancestor package-lock.json (e.g., a global npm install).
  outputFileTracingRoot: new URL("../", import.meta.url).pathname.replace(/\/$/, ""),
};
export default nextConfig;
