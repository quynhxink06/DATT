import React, { useEffect, useState } from 'react';
import { WifiOff } from 'lucide-react';

export const NetworkBanner: React.FC = () => {
  const [isOffline, setIsOffline] = useState<boolean>(
    typeof navigator !== 'undefined' ? !navigator.onLine : false
  );

  useEffect(() => {
    const handleOnline = () => setIsOffline(false);
    const handleOffline = () => setIsOffline(true);

    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, []);

  if (!isOffline) return null;

  return (
    <div
      role="alert"
      className="w-full px-4 py-2 text-xs sm:text-sm font-medium flex items-center justify-center gap-2"
      style={{
        backgroundColor: 'var(--status-danger-bg)',
        borderBottom: '1px solid var(--status-danger-border)',
        color: 'var(--status-danger-text)',
        zIndex: 'var(--z-sticky)',
      }}
    >
      <WifiOff className="w-4 h-4 shrink-0" />
      <span>Mất kết nối mạng. Vui lòng kiểm tra Wi-Fi / Internet của bạn.</span>
    </div>
  );
};
