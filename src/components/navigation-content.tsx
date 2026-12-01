'use client'

import { useState, useMemo, useEffect } from 'react'
import type { NavigationData, NavigationItem, NavigationSubItem } from '@/types/navigation'
import type { SiteConfig } from '@/types/site'
import { NavigationCard } from '@/components/navigation-card'
import { Sidebar } from '@/components/sidebar'
import { SearchBar } from '@/components/search-bar'
import { ModeToggle } from '@/components/mode-toggle'
import { Footer } from '@/components/footer'
import { FeaturedProjects } from '@/components/featured-projects'
import { Github, Puzzle, Send, FileText } from 'lucide-react'
import { Button } from "@/registry/new-york/ui/button"
import Link from 'next/link'
import { cn } from '@/lib/utils'
import { Menu } from 'lucide-react'
import { WechatFeedbackButton } from '@/components/wechat-official-account'

interface NavigationContentProps {
  navigationData: NavigationData
  siteData: SiteConfig
}

export function NavigationContent({ navigationData, siteData }: NavigationContentProps) {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  // 教学资源导航默认收起，让自研项目优先展示
  const [showResources, setShowResources] = useState(false)

  // 修复类型检查和搜索逻辑
  const searchResults = useMemo(() => {
    const query = searchQuery.toLowerCase().trim()
    if (!query) return []

    const results: Array<{
      category: NavigationItem
      items: (NavigationItem | NavigationSubItem)[]
      subCategories: Array<{
        title: string
        items: (NavigationItem | NavigationSubItem)[]
      }>
    }> = []

    navigationData.navigationItems.forEach(category => {
      // 搜索主分类下的项目（只搜索启用的）
      const items = (category.items || []).filter(item => {
        if (item.enabled === false) return false
        const titleMatch = item.title.toLowerCase().includes(query)
        const descMatch = item.description?.toLowerCase().includes(query)
        return titleMatch || descMatch
      })

      // 搜索子分类下的项目（只搜索启用的）
      const subResults: Array<{
        title: string
        items: (NavigationItem | NavigationSubItem)[]
      }> = []

      if (category.subCategories) {
        category.subCategories.forEach(sub => {
          if (sub.enabled === false) return
          const subItems = (sub.items || []).filter(item => {
            if (item.enabled === false) return false
            const titleMatch = item.title.toLowerCase().includes(query)
            const descMatch = item.description?.toLowerCase().includes(query)
            return titleMatch || descMatch
          })

          if (subItems.length > 0) {
            subResults.push({
              title: sub.title,
              items: subItems
            })
          }
        })
      }

      // 只有当主分类或子分类有匹配结果时才添加到结果中
      if (items.length > 0 || subResults.length > 0) {
        results.push({
          category,
          items,
          subCategories: subResults
        })
      }
    })

    // 调试信息
    if (query && results.length > 0) {
      console.log('搜索结果:', {
        query,
        totalResults: results.length,
        results: results.map(r => ({
          category: r.category.title,
          mainItems: r.items.length,
          subCategories: r.subCategories.map(s => ({
            title: s.title,
            items: s.items.length
          }))
        }))
      })
    }

    return results
  }, [navigationData, searchQuery])

  const handleSearch = (query: string) => {
    setSearchQuery(query)
  }

  // 侧栏点击分类时，先展开「教学资源导航」再滚动定位
  useEffect(() => {
    const handleScrollToCategory = (event: Event) => {
      const detail = (event as CustomEvent<{ id?: string }>).detail
      if (!detail?.id) return
      setShowResources(true)
      // 等折叠展开完成后再滚动，避免目标节点尚未渲染
      requestAnimationFrame(() => {
        setTimeout(() => {
          document.getElementById(detail.id!)?.scrollIntoView({ behavior: 'smooth' })
        }, 60)
      })
    }
    window.addEventListener('navsphere:scroll-to', handleScrollToCategory)
    return () => window.removeEventListener('navsphere:scroll-to', handleScrollToCategory)
  }, [])

  return (
    // lg 以下收起侧栏为抽屉，避免窄屏被 w-64 侧栏挤占主内容
    <div className="flex min-h-screen flex-col lg:flex-row">
      <div className="hidden lg:block">
        <Sidebar
          navigationData={navigationData}
          siteInfo={siteData}
          className="sticky top-0 h-screen"
        />
      </div>

      <div className={cn(
        "fixed inset-0 z-50 bg-background/80 backdrop-blur-sm transition-all lg:hidden",
        isSidebarOpen ? "opacity-100" : "pointer-events-none opacity-0"
      )}>
        <div className={cn(
          "fixed inset-y-0 left-0 w-3/4 max-w-xs transform bg-background shadow-lg transition-transform duration-200 ease-in-out",
          isSidebarOpen ? "translate-x-0" : "-translate-x-full"
        )}>
          <Sidebar
            navigationData={navigationData}
            siteInfo={siteData}
            onClose={() => setIsSidebarOpen(false)}
          />
        </div>
      </div>

      <main className="flex-1">
        <div className="sticky top-0 bg-background/90 backdrop-blur-sm z-30 px-3 sm:px-6 py-2">
          <div className="flex items-center gap-3">
            <div className="flex-1">
              <SearchBar
                navigationData={navigationData}
                onSearch={handleSearch}
                searchResults={searchResults}
                searchQuery={searchQuery}
                siteConfig={siteData}
              />
            </div>
            <div className="flex items-center gap-1">
              <Link
                href="/mineru"
                aria-label="MinerU 文档解析"
              >
                <Button
                  variant="ghost"
                  size="icon"
                  className="hover:bg-accent hover:text-accent-foreground"
                >
                  <FileText className="h-5 w-5" />
                </Button>
              </Link>
              <Link
                href="/submit"
                aria-label="投稿网站"
              >
                <Button
                  variant="ghost"
                  size="icon"
                  className="hover:bg-accent hover:text-accent-foreground"
                >
                  <Send className="h-5 w-5" />
                </Button>
              </Link>
              <ModeToggle />
              <Link
                href="https://github.com/tianyaxiang/NavSphere"
                target="_blank"
                rel="noopener noreferrer"
                aria-label="访问 GitHub 仓库"
              >
                <Button
                  variant="ghost"
                  size="icon"
                  className="hover:bg-accent hover:text-accent-foreground"
                >
                  <Github className="h-5 w-5" />
                </Button>
              </Link>
              <Link
                href="https://github.com/tianyaxiang/navsphere-extension"
                target="_blank"
                rel="noopener noreferrer"
                aria-label="下载浏览器插件"
              >
                <Button
                  variant="ghost"
                  size="icon"
                  className="hover:bg-accent hover:text-accent-foreground"
                >
                  <Puzzle className="h-5 w-5" />
                </Button>
              </Link>
              {/* 公众号反馈入口：扫码留言报错/需求 */}
              <WechatFeedbackButton />
              <Button
                variant="ghost"
                size="icon"
                className="lg:hidden"
                onClick={() => setIsSidebarOpen(!isSidebarOpen)}
              >
                <Menu className="h-5 w-5" />
              </Button>
            </div>
          </div>
        </div>

        <div className="px-3 sm:px-6 py-3 sm:py-6">
          <div className="space-y-6">
            <FeaturedProjects siteData={siteData} />

            <section aria-labelledby="resources-heading" className="pt-2">
              <div className="mb-1 flex items-center gap-3">
                <h2 id="resources-heading" className="text-base font-medium tracking-tight">
                  教学资源导航
                </h2>
                <span className="rounded-full bg-secondary px-2 py-0.5 text-[10px] font-medium text-secondary-foreground">
                  {navigationData.navigationItems.reduce(
                    (sum, category) =>
                      sum +
                      (category.items || []).filter((item) => item.enabled !== false).length +
                      (category.subCategories || []).reduce(
                        (n, sub) =>
                          n + (sub.items || []).filter((item) => item.enabled !== false).length,
                        0,
                      ),
                    0,
                  )}{' '}
                  个站点
                </span>
                <div className="h-px flex-1 bg-border" />
                <button
                  type="button"
                  onClick={() => setShowResources((value) => !value)}
                  className="shrink-0 rounded-md border px-2.5 py-1 text-xs text-muted-foreground transition-colors hover:border-foreground/20 hover:text-foreground"
                >
                  {showResources ? '收起' : '展开'}
                </button>
              </div>
              <p className="mb-3 text-sm text-muted-foreground">
                精选的备课、出题、课堂互动与效率工具，按用途分组；点开后再浏览具体站点。
              </p>

              {showResources && (
                <div className="space-y-6">
                  {navigationData.navigationItems.map((category) => (
                    <section key={category.id} id={category.id} className="scroll-m-16">
                      <div className="space-y-4">
                        <h2 className="text-base font-medium tracking-tight">
                          {category.title}
                        </h2>

                        {/* 一级分类下直接挂载的站点 */}
                        {category.items && category.items.filter((item) => item.enabled !== false).length > 0 && (
                          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
                            {category.items.filter((item) => item.enabled !== false).map((item) => (
                              <NavigationCard key={item.id} item={item} siteConfig={siteData} />
                            ))}
                          </div>
                        )}

                        {/* 二级分类及其站点 */}
                        {category.subCategories && category.subCategories.length > 0 &&
                          category.subCategories
                            .filter((subCategory) => subCategory.enabled !== false)
                            .map((subCategory) => {
                              const visibleItems = (subCategory.items || []).filter(
                                (item) => item.enabled !== false
                              )
                              if (visibleItems.length === 0) return null
                              return (
                            <div key={subCategory.id} id={subCategory.id} className="space-y-3">
                              <h3 className="text-sm font-medium text-muted-foreground">
                                {subCategory.title}
                              </h3>
                              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
                                {visibleItems.map((item) => (
                                  <NavigationCard key={item.id} item={item} siteConfig={siteData} />
                                ))}
                              </div>
                            </div>
                              )
                            })}
                      </div>
                    </section>
                  ))}
                </div>
              )}
            </section>
          </div>
        </div>
        {/* 页脚 */}
        <Footer siteInfo={siteData} />
      </main>
    </div>
  )
}
