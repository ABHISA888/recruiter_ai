import React from 'react';
import { ArrowUp } from 'lucide-react';

interface FooterProps {
  onNavigateHash: (hash: string) => void;
  onOpenSample: () => void;
  onOpenDemoStatus: () => void;
}

const Footer: React.FC<FooterProps> = ({ onNavigateHash, onOpenSample, onOpenDemoStatus }) => {
  const handleHashClick = (e: React.MouseEvent<HTMLAnchorElement>, hash: string) => {
    e.preventDefault();
    onNavigateHash(hash);
  };

  return (
    <footer className="py-20 border-t border-white/5 bg-black">
      <div className="max-w-7xl mx-auto px-6">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-12 mb-16">
          <div className="col-span-1 md:col-span-2">
            <a
              href="#top"
              onClick={(e) => handleHashClick(e, '#top')}
              className="inline-flex items-center gap-3 mb-6 rounded-full pr-2"
            >
              <svg width="32" height="32" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" className="text-white">
                <path d="M12 2L14.85 9.15L22 12L14.85 14.85L12 22L9.15 14.85L2 12L9.15 9.15L12 2Z" fill="currentColor" />
              </svg>
              <span className="text-2xl font-black tracking-tighter text-white">RecruiterAI</span>
            </a>
            <p className="text-gray-400 max-w-sm mb-8">
              The future of hiring interaction is intelligence. Sourcing should be the most natural way to build world-class products.
            </p>
            <div className="flex flex-wrap gap-3">
              <a
                href="#top"
                onClick={(e) => handleHashClick(e, '#top')}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-white/5 border border-white/10 text-xs font-bold text-gray-200 hover:bg-white/10 hover:text-white transition-colors"
              >
                <ArrowUp className="w-3.5 h-3.5" />
                Back to top
              </a>
              <button
                type="button"
                onClick={onOpenSample}
                className="inline-flex items-center px-4 py-2 rounded-full bg-white/10 border border-white/15 text-xs font-bold text-white hover:bg-white/20 transition-colors"
              >
                Try a sample
              </button>
            </div>
          </div>

          <div>
            <h4 className="text-white font-bold mb-6">Product</h4>
            <ul className="space-y-4 text-gray-400">
              <li>
                <a href="#simulator" onClick={(e) => handleHashClick(e, '#simulator')} className="hover:text-white transition-colors">
                  Features
                </a>
              </li>
              <li>
                <a href="#process" onClick={(e) => handleHashClick(e, '#process')} className="hover:text-white transition-colors">
                  Process
                </a>
              </li>
              <li>
                <a href="#integrations" onClick={(e) => handleHashClick(e, '#integrations')} className="hover:text-white transition-colors">
                  Integrations
                </a>
              </li>
              <li>
                <a href="#faq" onClick={(e) => handleHashClick(e, '#faq')} className="hover:text-white transition-colors">
                  Pricing
                </a>
              </li>
            </ul>
          </div>

          <div>
            <h4 className="text-white font-bold mb-6">Company</h4>
            <ul className="space-y-4 text-gray-400">
              <li>
                <a href="#top" onClick={(e) => handleHashClick(e, '#top')} className="hover:text-white transition-colors">
                  About
                </a>
              </li>
              <li>
                <a href="#testimonials" onClick={(e) => handleHashClick(e, '#testimonials')} className="hover:text-white transition-colors">
                  Customers
                </a>
              </li>
              <li>
                <button type="button" onClick={onOpenDemoStatus} className="hover:text-white transition-colors text-left">
                  Privacy
                </button>
              </li>
              <li>
                <button type="button" onClick={onOpenDemoStatus} className="hover:text-white transition-colors text-left">
                  Terms
                </button>
              </li>
            </ul>
          </div>
        </div>

        <div className="pt-8 border-t border-white/5 flex flex-col md:flex-row justify-between items-center gap-4 text-sm text-gray-500">
          <p>© 2026 RecruiterAI. All rights reserved.</p>
          <p>Built for the future of talent.</p>
        </div>
      </div>
    </footer>
  );
};

export default Footer;
