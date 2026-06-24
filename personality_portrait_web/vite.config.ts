import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');

  return {
    server: {
      port: 5173,
      proxy: {
        '/api/bigfive': {
          target: env.VITE_BIGFIVE_PROXY_TARGET || 'http://localhost:8000',
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api\/bigfive/, ''),
        },
        '/api/image': {
          target: env.VITE_IMAGE_PROXY_TARGET || 'http://localhost:8001',
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api\/image/, ''),
        },
        '/api/extract': {
          target: env.VITE_EXTRACT_PROXY_TARGET || 'http://localhost:8002',
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api\/extract/, ''),
        },
      },
    },
  };
});
