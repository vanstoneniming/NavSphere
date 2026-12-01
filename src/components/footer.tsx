import type { SiteConfig } from '@/types/site'

interface FooterProps {
  siteInfo: SiteConfig
}

/**
 * 站点页脚：仅版权信息。
 * 公众号二维码统一在首页「自媒体」区展示，避免重复。
 */
export function Footer({ siteInfo }: FooterProps) {
  const currentYear = new Date().getFullYear()

  return (
    <footer className="border-t py-5">
      <div className="container flex flex-col items-center gap-2 px-4">
        <p className="text-center text-xs text-muted-foreground">
          {currentYear} {siteInfo.basic.title}
        </p>
      </div>
    </footer>
  )
}
