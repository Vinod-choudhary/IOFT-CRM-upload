import { useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Eye, EyeOff, LockKeyhole, Mail, ShieldCheck, Orbit, ScanFace, Layers3 } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function Login() {
  const { login, isLoading } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    try {
      await login(email.trim(), password);
      const destination = (location.state as { from?: { pathname?: string; search?: string; hash?: string } } | null)?.from;
      navigate(destination?.pathname ? `${destination.pathname}${destination.search ?? ""}${destination.hash ?? ""}` : "/dashboard", { replace: true });
    } catch {
      setError("Unable to sign in with those credentials. Please verify your details and try again.");
    }
  };

  return (
    <main className="ioft-login min-h-screen overflow-hidden px-4 py-8 sm:px-6">
      <div className="login-orbit orbit-one" /><div className="login-orbit orbit-two" />
      <section className="relative mx-auto grid min-h-[min(780px,calc(100vh-4rem))] w-full max-w-6xl overflow-hidden rounded-[28px] border border-white/10 bg-[#171123] shadow-2xl lg:grid-cols-[1.08fr_.92fr]">
        <div className="login-visual relative hidden flex-col justify-between overflow-hidden p-10 text-white lg:flex xl:p-14">
          <div className="absolute inset-0 login-grid" />
          <div className="absolute inset-0 bg-gradient-to-br from-[#321b50]/80 via-[#1b1530]/60 to-[#0d1020]/95" />
          <div className="relative z-10">
            <div className="flex items-center gap-3"><div className="grid h-12 w-12 place-items-center rounded-2xl border border-purple-200/30 bg-purple-300/15"><Orbit size={26} /></div><div><p className="font-bold tracking-wide">IOFT</p><p className="text-[10px] uppercase tracking-[.24em] text-purple-200">Futuristic Technologies</p></div></div>
            <div className="mt-24 max-w-lg"><p className="text-xs font-semibold uppercase tracking-[.28em] text-purple-200">Institutional Operations Platform</p><h1 className="mt-5 text-5xl font-semibold leading-[1.12] tracking-tight xl:text-6xl">Manage beyond<br /><span className="text-purple-300">boundaries.</span></h1><p className="mt-6 max-w-md text-base leading-7 text-purple-100/75">One connected workspace for people, institutions, training and immersive technology.</p></div>
          </div>
          <div className="relative z-10 grid grid-cols-3 gap-3">
            <div className="rounded-2xl border border-white/10 bg-white/5 p-4 backdrop-blur"><ScanFace className="mb-3 text-purple-300" size={21}/><p className="text-xs font-semibold">Secure access</p><p className="mt-1 text-[10px] text-purple-100/60">Protected workspace</p></div>
            <div className="rounded-2xl border border-white/10 bg-white/5 p-4 backdrop-blur"><Layers3 className="mb-3 text-purple-300" size={21}/><p className="text-xs font-semibold">Connected teams</p><p className="mt-1 text-[10px] text-purple-100/60">Unified operations</p></div>
            <div className="rounded-2xl border border-white/10 bg-white/5 p-4 backdrop-blur"><Orbit className="mb-3 text-purple-300" size={21}/><p className="text-xs font-semibold">AR / VR vision</p><p className="mt-1 text-[10px] text-purple-100/60">Future-ready learning</p></div>
          </div>
          <div className="absolute right-[-70px] top-[28%] h-80 w-80 rounded-full border border-purple-300/20"/><div className="absolute right-[-20px] top-[34%] h-64 w-64 rounded-full border border-purple-300/20"/><div className="absolute right-[70px] top-[43%] h-28 w-28 rounded-full bg-purple-400/10 blur-2xl"/>
        </div>

        <div className="flex items-center justify-center bg-[#fbfaff] px-6 py-10 sm:px-12 lg:px-14">
          <div className="w-full max-w-md">
            <div className="mb-10 flex items-center gap-3 lg:hidden"><div className="grid h-12 w-12 place-items-center rounded-2xl bg-[#7545c8] text-white"><Orbit size={25}/></div><div><h1 className="text-xl font-bold text-[#251638]">IOFT CRM</h1><p className="text-[10px] uppercase tracking-[.18em] text-[#8a7a9e]">Futuristic Technologies</p></div></div>
            <div className="mb-8"><p className="text-xs font-bold uppercase tracking-[.2em] text-[#8058bd]">Welcome to IOFT</p><h2 className="mt-3 text-3xl font-bold tracking-tight text-[#251d32]">Welcome back</h2><p className="mt-2 text-sm leading-6 text-[#7d7489]">Sign in to continue to your secure CRM workspace.</p></div>
            <form onSubmit={handleSubmit} className="space-y-5">
              <div><label htmlFor="login-email" className="mb-2 block text-sm font-semibold text-[#3b3348]">Email address</label><div className="relative"><Mail className="absolute left-4 top-1/2 -translate-y-1/2 text-[#9a8eaa]" size={19}/><input id="login-email" type="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="name@company.com" required autoComplete="username" className="w-full rounded-xl border border-[#e6dfef] bg-white py-3.5 pl-12 pr-4 text-base text-[#292238] outline-none transition focus:border-[#8b5bd2] focus:ring-4 focus:ring-purple-100"/></div></div>
              <div><label htmlFor="login-password" className="mb-2 block text-sm font-semibold text-[#3b3348]">Password</label><div className="relative"><LockKeyhole className="absolute left-4 top-1/2 -translate-y-1/2 text-[#9a8eaa]" size={19}/><input id="login-password" type={showPassword?"text":"password"} value={password} onChange={e=>setPassword(e.target.value)} placeholder="Enter your password" required autoComplete="current-password" className="w-full rounded-xl border border-[#e6dfef] bg-white py-3.5 pl-12 pr-12 text-base text-[#292238] outline-none transition focus:border-[#8b5bd2] focus:ring-4 focus:ring-purple-100"/><button type="button" onClick={()=>setShowPassword(v=>!v)} aria-label={showPassword?"Hide password":"Show password"} className="absolute right-3 top-1/2 grid h-10 w-10 -translate-y-1/2 place-items-center rounded-lg text-[#93879f] hover:bg-purple-50">{showPassword?<EyeOff size={19}/>:<Eye size={19}/>}</button></div></div>
              <div className="flex flex-wrap items-center justify-between gap-3"><label className="flex min-h-11 cursor-pointer items-center gap-2 text-sm text-[#71677d]"><input type="checkbox" checked={rememberMe} onChange={e=>setRememberMe(e.target.checked)} className="h-4 w-4 accent-[#7545c8]"/>Remember me</label><a href="/forgot-password" className="flex min-h-11 items-center text-sm font-bold text-[#7545c8] hover:text-[#57319b]">Forgot password?</a></div>
              {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
              <button type="submit" disabled={isLoading} className="flex min-h-12 w-full items-center justify-center rounded-xl bg-gradient-to-r from-[#7545c8] to-[#9368d8] px-5 py-3.5 text-sm font-bold text-white shadow-lg shadow-purple-200 transition hover:-translate-y-0.5 hover:shadow-xl disabled:cursor-not-allowed disabled:opacity-60">{isLoading?"Signing in…":"Sign in to IOFT CRM"}</button>
            </form>
            <div className="mt-9 flex items-start gap-3 rounded-xl border border-[#ece6f4] bg-white p-4"><ShieldCheck className="mt-0.5 shrink-0 text-[#8058bd]" size={19}/><p className="text-xs leading-5 text-[#81778d]">Authorized personnel only. Access is governed by your assigned role and IOFT security policies.</p></div>
            <p className="mt-7 text-center text-[11px] text-[#a39aaf]">© 2026 Institute of Futuristic Technologies</p>
          </div>
        </div>
      </section>
      <style>{`.ioft-login{position:relative;background:radial-gradient(ellipse at 15% 15%,#e9defb 0,transparent 36%),radial-gradient(ellipse at 90% 90%,#e4d8f8 0,transparent 38%),#f7f4fc}.login-grid{background-image:linear-gradient(rgba(203,180,245,.08) 1px,transparent 1px),linear-gradient(90deg,rgba(203,180,245,.08) 1px,transparent 1px);background-size:38px 38px;mask-image:linear-gradient(to bottom,black,transparent)}.login-orbit{position:absolute;border:1px solid rgba(117,69,200,.13);border-radius:50%;pointer-events:none}.orbit-one{width:340px;height:340px;top:-170px;left:-110px}.orbit-two{width:480px;height:480px;right:-230px;bottom:-240px}@media(max-width:1023px){.ioft-login{padding:12px}.ioft-login section{min-height:calc(100vh - 24px);border-radius:22px}.ioft-login section>div:last-child{padding:36px 24px}}`}</style>
    </main>
  );
}
