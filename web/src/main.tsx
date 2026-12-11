import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import '@lichess-org/chessground/assets/chessground.base.css';
import '@lichess-org/chessground/assets/chessground.brown.css';
import '@lichess-org/chessground/assets/chessground.cburnett.css';
import './styles.css';
import App from './App';
import { LanguageProvider } from './i18n/LanguageProvider';
import { InlineVideoProvider } from './components/InlineVideoPlayer';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <LanguageProvider>
      <InlineVideoProvider>
        <App />
      </InlineVideoProvider>
    </LanguageProvider>
  </StrictMode>
);
