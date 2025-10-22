import React from 'react';
import ReactDOM from 'react-dom/client';
import './output.css';
import BarManagementDashboard from './BarManagementDashboard';

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(
  <React.StrictMode>
    <BarManagementDashboard />
  </React.StrictMode>
);