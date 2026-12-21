import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Droplets, Eye, EyeOff, PackageCheck, ShieldCheck, Truck } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { Input } from '../components/Input';
import Button from '../components/Button';

const POINTS = [
  { icon: PackageCheck, text: 'Stock and orders in one place' },
  { icon: Truck, text: 'Every courier sees only their own customers' },
  { icon: ShieldCheck, text: 'Every action is recorded' },
];

const Login = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const navigate = useNavigate();
  const { login } = useAuth();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsLoading(true);

    try {
      // FastAPI OAuth2 requires form data (URLSearchParams)
      const params = new URLSearchParams();
      params.append('username', email);
      params.append('password', password);

      const response = await api.post('/auth/login', params, {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
      });

      const loggedInUser = await login(response.data.access_token);
      navigate(loggedInUser.role === 'courier' ? '/courier' : '/', { replace: true });
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to login. Check your credentials.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="grid min-h-dvh lg:grid-cols-2">
      {/* Brand panel (desktop only) */}
      <div className="hidden flex-col justify-between bg-gradient-to-br from-blue-700 to-blue-900 p-12 text-white lg:flex">
        <div className="flex items-center gap-3 text-xl font-bold"><Droplets className="h-7 w-7" aria-hidden /> Engine Oil Logistics</div>
        <div>
          <p className="max-w-md text-3xl font-bold leading-tight">Warehouse, orders and couriers, under control.</p>
          <ul className="mt-8 space-y-4">
            {POINTS.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3 text-blue-50"><Icon className="h-5 w-5 shrink-0" aria-hidden /> {text}</li>
            ))}
          </ul>
        </div>
        <p className="text-sm text-blue-100">Engine oil distribution management</p>
      </div>

      {/* Form */}
      <div className="flex items-center justify-center bg-gray-50 px-4 py-10">
        <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-lg sm:p-8">
          <div className="mb-8 text-center">
            <span className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-blue-600 text-white lg:hidden"><Droplets className="h-6 w-6" aria-hidden /></span>
            <h1 className="text-2xl font-bold text-gray-900">Engine Oil Logistics</h1>
            <p className="mt-1 text-gray-600">Sign in to your account</p>
          </div>

          {error && (
            <div role="alert" className="mb-5 rounded-lg border border-red-200 bg-red-50 p-3 text-sm font-medium text-red-900">{error}</div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            <Input label="Email Address" type="email" required autoComplete="username" value={email}
              onChange={(e) => setEmail(e.target.value)} placeholder="admin@company.az" />

            <div className="relative">
              <Input label="Password" type={showPassword ? 'text' : 'password'} required autoComplete="current-password"
                value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" className="pr-11" />
              <button type="button" onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? 'Hide password' : 'Show password'} aria-pressed={showPassword}
                className="absolute bottom-1 right-1 rounded-md p-2 text-gray-600 hover:bg-gray-100 focus-visible:outline-2 focus-visible:outline-blue-600">
                {showPassword ? <EyeOff className="h-5 w-5" aria-hidden /> : <Eye className="h-5 w-5" aria-hidden />}
              </button>
            </div>

            <Button type="submit" size="lg" block loading={isLoading}>{isLoading ? 'Signing in...' : 'Sign In'}</Button>
          </form>
        </div>
      </div>
    </div>
  );
};

export default Login;
