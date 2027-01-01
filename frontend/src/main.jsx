import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App.jsx';
import {ClerkProvider} from '@clerk/react';
import './styles.css';

const clerkPublishableKey=import.meta.env.VITE_CLERK_PUBLISHABLE_KEY;
ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    {clerkPublishableKey ? <ClerkProvider publishableKey={clerkPublishableKey}><App /></ClerkProvider> : <div style={{padding:32,fontFamily:'system-ui'}}>Clerk is not configured. Add VITE_CLERK_PUBLISHABLE_KEY in Vercel.</div>}
  </React.StrictMode>
);