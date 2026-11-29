import {createRoot} from 'react-dom/client';
import '@fontsource/ibm-plex-mono/400.css';
import '@fontsource/ibm-plex-mono/500.css';
import '@fontsource/ibm-plex-mono/600.css';
import '@fontsource/plus-jakarta-sans/400.css';
import '@fontsource/plus-jakarta-sans/500.css';
import '@fontsource/plus-jakarta-sans/600.css';
import '@fontsource/plus-jakarta-sans/700.css';
import App from './App.tsx';
import './index.css';

// The 3D labels are drawn on canvas textures, which do not wait for web fonts:
// load the faces they use first (falls back to the system fonts if loading fails).
const faces = [
  '500 22px "IBM Plex Mono"',
  '600 20px "Plus Jakarta Sans"',
  '700 38px "Plus Jakarta Sans"',
];
Promise.all(faces.map((f) => document.fonts.load(f)))
  .catch(() => undefined)
  .then(() => {
    createRoot(document.getElementById('root')!).render(<App />);
  });
