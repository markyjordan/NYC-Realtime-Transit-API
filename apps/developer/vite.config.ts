import react, { reactCompilerPreset } from '@vitejs/plugin-react'
import babel from '@rolldown/plugin-babel'
import { unplugin as stylex } from '@stylexjs/unplugin'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  envDir: '../../',
  plugins: [
    stylex.vite({
      useCSSLayers: { before: ['reset'] },
      unstable_moduleResolution: {
        type: 'commonJS',
        rootDir: process.cwd(),
      },
    }),
    react(),
    babel({ presets: [reactCompilerPreset()] }),
  ],
})
