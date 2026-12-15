// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import js from '@eslint/js'
import globals from 'globals'
import tseslint from 'typescript-eslint'
import { defineConfig, globalIgnores } from 'eslint/config'

// The same limits as frontend/eslint.config.js, for the Playwright tests and their helpers.
export default defineConfig([
  globalIgnores(['node_modules', 'playwright-report', 'test-results']),
  {
    files: ['**/*.{ts,mjs}'],
    extends: [js.configs.recommended, tseslint.configs.recommended],
    languageOptions: {
      globals: globals.node,
    },
    rules: {
      // Same complexity limit as the backend (Ruff, pyproject.toml).
      complexity: ['error', 15],
      'max-lines-per-function': [
        'error',
        { max: 150, skipBlankLines: true, skipComments: true, IIFEs: true },
      ],
    },
  },
])
