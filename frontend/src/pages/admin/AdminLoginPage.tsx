import React, { useState, useEffect } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { ArrowLeft, Lock, Mail, LogIn, AlertCircle, ShieldCheck, Eye, EyeOff } from 'lucide-react';
import { useAuthStore } from '../../store/authStore';

export const AdminLoginPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const { login, isAuthenticated, user, isInitialized } = useAuthStore();
  const navigate = useNavigate();
  const location = useLocation();

  const fromState = (location.state as any)?.from?.pathname;
  const redirectTarget = fromState && fromState.startsWith('/admin') && fromState !== '/admin/login'
    ? fromState
    : '/admin/dashboard';

  useEffect(() => {
    if (isInitialized && isAuthenticated && user && (user.role === 'ADMIN' || user.is_staff)) {
      navigate(redirectTarget, { replace: true });
    }
  }, [isInitialized, isAuthenticated, user, navigate, redirectTarget]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    const cleanEmail = email.trim();
    if (!cleanEmail || !password) {
      setError('Please enter both your manager email and password.');
      return;
    }

    setSubmitting(true);
    try {
      await login(cleanEmail, password);
      navigate(redirectTarget, { replace: true });
    } catch (err: any) {
      const detail =
        err?.response?.data?.detail ||
        err?.response?.data?.message ||
        'Authentication failed. Please check your manager credentials.';
      setError(String(detail));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-metal-950 flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8 relative overflow-hidden">
      {/* Subtle Workshop Grid Background */}
      <div className="absolute inset-0 bg-architectural-grid opacity-50 pointer-events-none" />

      {/* Back to Public Site */}
      <div className="absolute top-6 left-6 z-10">
        <Link
          to="/"
          className="inline-flex items-center space-x-2 text-xs font-semibold text-gray-400 hover:text-white bg-metal-900 hover:bg-metal-800 px-3 py-2 rounded-lg border border-metal-800 transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Website</span>
        </Link>
      </div>

      {/* Brand Header */}
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center z-10">
        <Link to="/" className="inline-block mb-3">
          <img
            src="/hara-logo-transparent.png"
            alt="HARA WORKSHOP Logo"
            className="h-16 w-16 mx-auto object-contain p-1 rounded-full bg-white border-2 border-brand-red shadow-xl"
          />
        </Link>
        <h1 className="text-2xl font-black tracking-wider text-white uppercase">
          HARA <span className="text-brand-red">WORKSHOP</span>
        </h1>
        <p className="mt-1 text-xs tracking-widest text-metal-400 uppercase font-medium">
          Manager Catalog Administration
        </p>
      </div>

      {/* Login Card */}
      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md z-10">
        <div className="bg-metal-900/95 backdrop-blur-md py-8 px-6 sm:px-10 shadow-2xl rounded-2xl border border-metal-800 text-left space-y-6">
          <div>
            <h2 className="text-lg font-bold text-white uppercase tracking-wider">
              Manager Sign In
            </h2>
            <p className="text-xs text-gray-400 mt-1">
              Authorized workshop manager access only. Public registration is disabled.
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="p-3 bg-red-950/60 border border-red-700/60 rounded-lg flex items-start space-x-2 text-xs text-red-300"
            >
              <AlertCircle className="w-4 h-4 flex-shrink-0 text-red-400 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="admin-email" className="block text-xs font-semibold text-gray-300 mb-1.5">
                Manager Email
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-gray-500 absolute left-3 top-2.5" />
                <input
                  id="admin-email"
                  type="email"
                  autoComplete="username"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="manager@haraworkshop.com"
                  className="w-full bg-metal-950 border border-metal-700 rounded-lg pl-9 pr-3 py-2.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-red transition-colors"
                />
              </div>
            </div>

            <div>
              <label htmlFor="admin-password" className="block text-xs font-semibold text-gray-300 mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-gray-500 absolute left-3 top-2.5" />
                <input
                  id="admin-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="w-full bg-metal-950 border border-metal-700 rounded-lg pl-9 pr-10 py-2.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-red font-mono transition-colors"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-2.5 top-2 text-gray-400 hover:text-white p-0.5"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full bg-brand-red hover:bg-red-700 disabled:opacity-50 text-white font-bold py-2.5 px-4 rounded-lg text-xs uppercase tracking-wider transition-colors shadow-lg shadow-red-900/20 flex items-center justify-center space-x-2"
            >
              {submitting ? (
                <>
                  <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                  <span>Signing in...</span>
                </>
              ) : (
                <>
                  <LogIn className="w-4 h-4" />
                  <span>Sign In to Dashboard</span>
                </>
              )}
            </button>
          </form>
        </div>

        <div className="mt-6 flex items-center justify-center space-x-2 text-xs text-metal-500">
          <ShieldCheck className="w-3.5 h-3.5 text-brand-red" />
          <span>Protected Manager Session • JWT Encrypted</span>
        </div>
      </div>
    </div>
  );
};
