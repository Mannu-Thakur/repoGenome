import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import useAppStore from './store/useAppStore';
import './index.css';

window.addEventListener('storage', event => {
  if (event.storageArea === localStorage && (event.key === 'token' || event.key === null)) {
    useAppStore.getState().syncSession();
  }
});

const rootElement = document.getElementById('root');
if (!rootElement) throw new Error('Failed to find the root element');

const root = createRoot(rootElement);

root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
