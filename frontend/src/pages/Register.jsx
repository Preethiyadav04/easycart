import { useState } from 'react';
import { Link } from 'react-router-dom';
import { register } from '../api/auth.js';
import AuthLayout from '../components/auth/AuthLayout.jsx';
import AuthInput from '../components/auth/AuthInput.jsx';

function getApiErrors(error) {
  const data = error?.response?.data;
  if (!data) return { api: 'Unable to register. Please try again.' };
  if (typeof data === 'string') return { api: data };

  const toMessages = (value) => {
    if (Array.isArray(value)) {
      return value
        .flatMap((item) => (typeof item === 'string' ? item : toMessages(item)))
        .filter(Boolean);
    }
    if (typeof value === 'string') return [value];
    if (value && typeof value === 'object') {
      return Object.entries(value).flatMap(([key, nested]) =>
        toMessages(nested).map((message) => `${key}: ${message}`),
      );
    }
    return [];
  };

  const detailMessages = toMessages(data.detail);
  if (detailMessages.length) return { api: detailMessages.join(' ') };
  const messageMessages = toMessages(data.message);
  if (messageMessages.length) return { api: messageMessages.join(' ') };

  if (data.non_field_errors) {
    const messages = toMessages(data.non_field_errors);
    if (messages.length) return { api: messages.join(' ') };
  }

  const fieldErrors = {};
  Object.entries(data).forEach(([field, value]) => {
    if (field === 'detail' || field === 'message' || field === 'non_field_errors') return;
    const messages = toMessages(value);
    if (messages.length) fieldErrors[field] = messages.join(' ');
  });

  if (Object.keys(fieldErrors).length === 0) {
    return { api: 'Unable to register. Please check the submitted information.' };
  }
  return fieldErrors;
}

export default function Register() {
  const [role, setRole] = useState('CUSTOMER');
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone_number: '',
    password: '',
    confirm_password: '',
    shop_name: '',
  });
  const [showPassword, setShowPassword] = useState(false);
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState('');

  const updateField = (field) => (event) => {
    setForm((current) => ({ ...current, [field]: event.target.value }));
  };

  const validate = () => {
    const nextErrors = {};
    if (!form.full_name.trim()) nextErrors.full_name = 'Full name is required.';
    if (!form.email.trim()) nextErrors.email = 'Email is required.';
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) {
      nextErrors.email = 'Enter a valid email address.';
    }
    if (!form.phone_number.trim()) nextErrors.phone_number = 'Phone number is required.';
    if (!form.password) nextErrors.password = 'Password is required.';
    if (!form.confirm_password) nextErrors.confirm_password = 'Confirm your password.';
    else if (form.password !== form.confirm_password) {
      nextErrors.confirm_password = 'Passwords do not match.';
    }
    if (role === 'SELLER' && !form.shop_name.trim()) {
      nextErrors.shop_name = 'Shop name is required for seller registration.';
    }
    return nextErrors;
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (loading) return;

    setErrors({});
    setSuccess('');
    const nextErrors = validate();
    if (Object.keys(nextErrors).length) {
      setErrors(nextErrors);
      return;
    }

    const payload = {
      full_name: form.full_name.trim(),
      email: form.email.trim(),
      phone_number: form.phone_number.trim(),
      password: form.password,
      confirm_password: form.confirm_password,
      role,
    };

    if (role === 'SELLER') {
      payload.shop_name = form.shop_name.trim();
    }

    setLoading(true);
    try {
      await register(payload);
      setSuccess('Registration successful. You can log in immediately.');
      setForm({
        full_name: '',
        email: '',
        phone_number: '',
        password: '',
        confirm_password: '',
        shop_name: '',
      });
    } catch (error) {
      setErrors(getApiErrors(error));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout title="Create an account" subtitle="Join EasyCart as a customer or seller">
      <form className="space-y-5" onSubmit={handleSubmit} noValidate>
        {errors.api && (
          <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {errors.api}
          </div>
        )}
        {success && (
          <div role="status" className="rounded-lg border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700">
            {success}
          </div>
        )}

        <fieldset>
          <legend className="mb-2 block text-sm font-medium text-slate-800">Account role</legend>
          <div className="grid grid-cols-2 gap-3">
            {[
              ['CUSTOMER', 'Customer'],
              ['SELLER', 'Seller'],
            ].map(([value, label]) => (
              <label
                key={value}
                className={`cursor-pointer rounded-lg border px-3 py-3 text-center text-sm font-semibold ${
                  role === value
                    ? 'border-blue-600 bg-blue-50 text-blue-800'
                    : 'border-slate-300 text-slate-700'
                } focus-within:ring-2 focus-within:ring-blue-500 focus-within:ring-offset-2`}
              >
                <input
                  className="sr-only"
                  type="radio"
                  name="role"
                  value={value}
                  checked={role === value}
                  onChange={() => setRole(value)}
                />
                {label}
              </label>
            ))}
          </div>
        </fieldset>

        <AuthInput
          id="full_name"
          label="Full name"
          value={form.full_name}
          onChange={updateField('full_name')}
          error={errors.full_name}
          placeholder="Your full name"
          autoComplete="name"
          required
        />
        <AuthInput
          id="email"
          label="Email"
          type="email"
          value={form.email}
          onChange={updateField('email')}
          error={errors.email}
          placeholder="you@example.com"
          autoComplete="email"
          required
        />
        <AuthInput
          id="phone_number"
          label="Phone number"
          type="tel"
          value={form.phone_number}
          onChange={updateField('phone_number')}
          error={errors.phone_number}
          placeholder="Phone number"
          autoComplete="tel"
          required
        />

        {role === 'SELLER' && (
          <AuthInput
            id="shop_name"
            label="Shop name"
            value={form.shop_name}
            onChange={updateField('shop_name')}
            error={errors.shop_name}
            placeholder="Your shop name"
            autoComplete="organization"
            required
          />
        )}

        <AuthInput
          id="password"
          label="Password"
          type={showPassword ? 'text' : 'password'}
          value={form.password}
          onChange={updateField('password')}
          error={errors.password}
          placeholder="Create a password"
          autoComplete="new-password"
          required
          rightAction={
            <button
              type="button"
              onClick={() => setShowPassword((visible) => !visible)}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-sm font-medium text-blue-700"
              aria-label={showPassword ? 'Hide passwords' : 'Show passwords'}
            >
              {showPassword ? 'Hide' : 'Show'}
            </button>
          }
        />
        <AuthInput
          id="confirm_password"
          label="Confirm password"
          type={showPassword ? 'text' : 'password'}
          value={form.confirm_password}
          onChange={updateField('confirm_password')}
          error={errors.confirm_password}
          placeholder="Repeat your password"
          autoComplete="new-password"
          required
        />

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-lg bg-blue-700 px-4 py-3 font-semibold text-white transition hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading ? 'Creating account...' : 'Create account'}
        </button>
      </form>

      <p className="mt-6 text-center text-sm text-slate-600">
        Already have an account?{' '}
        <Link to="/login" className="font-semibold text-blue-700 hover:text-blue-800">
          Login
        </Link>
      </p>
    </AuthLayout>
  );
}
