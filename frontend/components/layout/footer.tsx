import Link from 'next/link';
import { siteConfig } from '@/config/site';
import { Logo } from '@/components/ui/logo';

export function Footer() {
  return (
    <footer className="border-t border-ink-600 bg-ink-900">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-12 sm:px-6 md:grid-cols-[1.4fr_2fr] lg:px-8">
        <div className="max-w-sm">
          <Logo />
          <p className="mt-4 text-sm leading-relaxed text-slate-400">{siteConfig.description}</p>
        </div>
        <div className="grid grid-cols-2 gap-8 sm:grid-cols-3">
          {siteConfig.footerGroups.map((group) => (
            <div key={group.title}>
              <h3 className="text-sm font-semibold text-white">{group.title}</h3>
              <ul className="mt-4 space-y-2.5">
                {group.links.map((link) => (
                  <li key={link.href}>
                    <Link href={link.href} className="text-sm text-slate-400 transition hover:text-white">
                      {link.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
      <div className="border-t border-ink-600">
        <p className="mx-auto max-w-7xl px-4 py-5 text-xs text-slate-500 sm:px-6 lg:px-8">
          © {new Date().getUTCFullYear()} DARK AI CLOUD. Tous droits réservés.
        </p>
      </div>
    </footer>
  );
}
