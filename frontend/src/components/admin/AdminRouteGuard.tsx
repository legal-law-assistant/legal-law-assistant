'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';
import { legalApi } from '../../services/api';

const ADMIN_VERIFIED_TOKEN_KEY = 'legal_ai_admin_verified_token';
const TOKEN_KEY = 'legal_ai_access_token';

export function AdminRouteGuard({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isDashboardRoot = pathname === '/admin';
  const [status, setStatus] = useState<'checking' | 'authorized' | 'denied'>(
    isDashboardRoot ? 'authorized' : 'checking'
  );
  const [errorMsg, setErrorMsg] = useState<string>('');

  useEffect(() => {
    if (isDashboardRoot) {
      setStatus('authorized');
      return;
    }

    const token = typeof window !== 'undefined' ? localStorage.getItem(TOKEN_KEY) : null;
    if (!token) {
      setErrorMsg('Vui lòng đăng nhập tài khoản Quản trị viên (ADMIN).');
      setStatus('denied');
      return;
    }

    // If this exact JWT was already verified as ADMIN in this session, keep authorized across tab switches
    if (typeof window !== 'undefined' && sessionStorage.getItem(ADMIN_VERIFIED_TOKEN_KEY) === token) {
      setStatus('authorized');
      return;
    }

    let active = true;
    setStatus('checking');
    legalApi
      .getAdminDashboard()
      .then(() => {
        if (active) {
          if (typeof window !== 'undefined') {
            sessionStorage.setItem(ADMIN_VERIFIED_TOKEN_KEY, token);
          }
          setStatus('authorized');
        }
      })
      .catch((err: any) => {
        if (active) {
          setErrorMsg(err?.message || 'Yêu cầu quyền Quản trị viên (ADMIN).');
          setStatus('denied');
        }
      });
    return () => {
      active = false;
    };
  }, [isDashboardRoot, pathname]);

  if (status === 'checking') {
    return (
      <div className="p-8 text-center text-sm text-slate-400">
        Đang xác thực quyền Quản trị viên (RBAC)...
      </div>
    );
  }

  if (status === 'denied') {
    return (
      <div className="max-w-md mx-auto mt-10 p-6 rounded-2xl border border-red-200 bg-red-50 text-center space-y-3 shadow-sm">
        <div className="text-sm font-bold text-red-800">Không có quyền truy cập trang Quản trị</div>
        <p className="text-xs font-medium text-red-700">{errorMsg}</p>
        <Link
          href="/admin"
          className="inline-flex items-center justify-center px-4 py-2 rounded-xl text-xs font-semibold bg-red-700 text-white hover:bg-red-800 transition"
        >
          Đăng nhập Admin Portal
        </Link>
      </div>
    );
  }

  return <>{children}</>;
}
