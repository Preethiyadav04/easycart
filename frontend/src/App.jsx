import { Link, Route, Routes } from 'react-router-dom';
import Login from './pages/Login.jsx';
import Register from './pages/Register.jsx';

function Home() {
  return (
    <main className="min-h-screen flex items-center justify-center bg-slate-50 px-6">
      <div className="text-center">
        <h1 className="text-3xl md:text-5xl font-bold text-slate-900">
          EasyCart – Multi-Vendor E-commerce Marketplace
        </h1>
        <nav className="mt-6 flex justify-center gap-4" aria-label="Account navigation">
          <Link className="font-medium text-blue-700 hover:text-blue-800" to="/login">
            Login
          </Link>
          <Link className="font-medium text-blue-700 hover:text-blue-800" to="/register">
            Register
          </Link>
        </nav>
      </div>
    </main>
  );
}

function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
    </Routes>
  );
}

export default App;