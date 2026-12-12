import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Menu, X } from 'lucide-react';
import { NAV_LINKS } from '../constants';
import Logo from './Logo';

interface NavbarProps {
  showContent: boolean;
  onNavigateHash: (hash: string) => void;
  onOpenSample: () => void;
  onOpenDemoStatus: () => void;
  menuButtonRef: React.RefObject<HTMLButtonElement | null>;
  isModalOpen: boolean;
  practiceModeEnabled?: boolean;
  onOpenPractice?: () => void;
}

const Navbar: React.FC<NavbarProps> = ({
  showContent,
  onNavigateHash,
  onOpenSample,
  onOpenDemoStatus,
  menuButtonRef,
  isModalOpen,
  practiceModeEnabled = false,
  onOpenPractice,
}) => {
  const [isScrolled, setIsScrolled] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    const handleScroll = () => setIsScrolled(window.scrollY > 50);
    window.addEventListener('scroll', handleScroll);
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  useEffect(() => {
    if (!mobileMenuOpen || isModalOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        setMobileMenuOpen(false);
        menuButtonRef.current?.focus();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [mobileMenuOpen, isModalOpen, menuButtonRef]);

  const handleLinkClick = (e: React.MouseEvent<HTMLAnchorElement>, href: string) => {
    e.preventDefault();
    setMobileMenuOpen(false);
    onNavigateHash(href);
  };

  return (
    <header className="fixed top-0 left-0 right-0 z-[60] transition-all duration-700 px-4 sm:px-6 py-4 sm:py-6">
      <div className="max-w-7xl mx-auto">
        <nav
          aria-label="Primary navigation"
          className={`w-full h-[65px] px-4 sm:px-6 lg:px-10 flex items-center justify-between transition-all duration-500 rounded-full border border-white/5 backdrop-blur-2xl ${
            isScrolled || mobileMenuOpen ? 'bg-black/75 border-white/15' : 'bg-transparent'
          }`}
        >
          {/* Brand/Logo - Home Link */}
          <a
            href="#top"
            onClick={(e) => handleLinkClick(e, '#top')}
            aria-label="RecruiterAI Home"
            className="flex items-center gap-2.5 sm:gap-3 cursor-pointer group rounded-full py-1 pr-2 shrink-0"
          >
            <Logo size={24} className="group-hover:rotate-[15deg] transition-transform duration-500" />
            <motion.span
              layoutId="logo-text"
              className="text-[18px] sm:text-[20px] font-black tracking-tighter text-white"
            >
              RecruiterAI
            </motion.span>
          </a>

          {/* Desktop Menu Links */}
          <div className="hidden lg:flex items-center gap-7 xl:gap-9">
            {NAV_LINKS.map((link, idx) => (
              <motion.a
                key={link.name}
                href={link.href}
                onClick={(e) => handleLinkClick(e, link.href)}
                initial={{ opacity: 0, y: 10 }}
                animate={showContent ? { opacity: 1, y: 0 } : {}}
                transition={{ delay: 0.1 + idx * 0.08 }}
                className="text-[14px] font-medium text-[#999999] hover:text-white transition-colors tracking-tight"
              >
                {link.name}
              </motion.a>
            ))}
          </div>

          {/* Desktop Actions */}
          <motion.div
            initial={{ opacity: 0, x: 20 }}
            animate={showContent ? { opacity: 1, x: 0 } : {}}
            transition={{ delay: 0.5 }}
            className="hidden lg:flex items-center gap-5"
          >
            <button
              type="button"
              onClick={onOpenDemoStatus}
              className="text-[14px] font-medium text-[#999999] hover:text-white transition-colors whitespace-nowrap"
            >
              About demo mode
            </button>
            {practiceModeEnabled && onOpenPractice && (
              <button
                type="button"
                onClick={onOpenPractice}
                className="border border-blue-400/40 bg-blue-500/15 text-blue-200 text-[14px] font-bold px-5 py-2.5 rounded-full hover:bg-blue-500/25 transition-all whitespace-nowrap"
              >
                Upload my resume
              </button>
            )}
            <button
              type="button"
              onClick={onOpenSample}
              className="bg-white text-black text-[14px] font-black px-6 py-2.5 rounded-full hover:bg-slate-200 transition-all whitespace-nowrap"
            >
              Try a sample
            </button>
          </motion.div>

          {/* Mobile Actions + Menu Toggle */}
          <div className="flex lg:hidden items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => {
                setMobileMenuOpen(false);
                onOpenSample();
              }}
              className="bg-white text-black text-xs sm:text-sm font-black px-3.5 sm:px-5 py-2 rounded-full hover:bg-slate-200 transition-all whitespace-nowrap"
            >
              Try a sample
            </button>
            <button
              ref={menuButtonRef}
              type="button"
              aria-expanded={mobileMenuOpen}
              aria-controls="mobile-nav-menu"
              aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              className="w-10 h-10 rounded-full border border-white/15 bg-white/5 hover:bg-white/15 text-white flex items-center justify-center transition-colors"
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </nav>

        {/* Mobile Navigation Drawer */}
        {mobileMenuOpen && (
          <div
            id="mobile-nav-menu"
            role="region"
            aria-label="Mobile navigation"
            className="lg:hidden mt-3 rounded-3xl border border-white/15 bg-black/95 backdrop-blur-2xl p-5 shadow-2xl"
          >
            <ul className="flex flex-col gap-1 mb-4">
              {NAV_LINKS.map((link) => (
                <li key={link.name}>
                  <a
                    href={link.href}
                    onClick={(e) => handleLinkClick(e, link.href)}
                    className="block w-full px-4 py-3 rounded-2xl text-base font-semibold text-gray-200 hover:text-white hover:bg-white/10 transition-colors"
                  >
                    {link.name}
                  </a>
                </li>
              ))}
            </ul>
            <div className="pt-4 border-t border-white/10 flex flex-col gap-2.5">
              {practiceModeEnabled && onOpenPractice && (
                <button
                  type="button"
                  onClick={() => {
                    setMobileMenuOpen(false);
                    onOpenPractice();
                  }}
                  className="w-full bg-blue-600 text-white text-sm font-black px-5 py-3 rounded-full hover:bg-blue-500 transition-all"
                >
                  Upload my resume
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  setMobileMenuOpen(false);
                  onOpenSample();
                }}
                className="w-full bg-white text-black text-sm font-black px-5 py-3 rounded-full hover:bg-slate-200 transition-all"
              >
                Try a sample
              </button>
              <button
                type="button"
                onClick={() => {
                  setMobileMenuOpen(false);
                  onOpenDemoStatus();
                }}
                className="w-full border border-white/20 bg-white/5 text-white text-sm font-semibold px-5 py-3 rounded-full hover:bg-white/10 transition-all"
              >
                About demo mode
              </button>
            </div>
          </div>
        )}
      </div>
    </header>
  );
};

export default Navbar;
