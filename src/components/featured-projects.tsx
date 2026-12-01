import type { SiteConfig } from '@/types/site'
import projectsData from '@/navsphere/content/projects.json'
import { WechatQrPanel } from '@/components/wechat-official-account'
import { ArrowUpRight, ExternalLink, Sparkles } from 'lucide-react'
import { cn } from '@/lib/utils'

interface Project {
  id: string
  name: string
  url: string
  domain: string
  summary: string
  highlights: string[]
  platforms: string[]
  status: 'online' | 'soon'
  accent: string
}

interface Channel {
  id: string
  name: string
  handle: string
  url: string
  frequency: string
  summary: string
  kind: 'qrcode' | 'link'
}

const ACCENTS: Record<string, { bar: string; chip: string; glow: string }> = {
  teal: {
    bar: 'bg-teal-500/70',
    chip: 'bg-teal-500/10 text-teal-700 dark:text-teal-300',
    glow: 'group-hover:border-teal-500/40',
  },
  indigo: {
    bar: 'bg-indigo-500/70',
    chip: 'bg-indigo-500/10 text-indigo-700 dark:text-indigo-300',
    glow: 'group-hover:border-indigo-500/40',
  },
  amber: {
    bar: 'bg-amber-500/70',
    chip: 'bg-amber-500/10 text-amber-700 dark:text-amber-300',
    glow: 'group-hover:border-amber-500/40',
  },
  rose: {
    bar: 'bg-rose-500/70',
    chip: 'bg-rose-500/10 text-rose-700 dark:text-rose-300',
    glow: 'group-hover:border-rose-500/40',
  },
}

function accentOf(key: string) {
  return ACCENTS[key] ?? ACCENTS.teal
}

/**
 * 首页顶部：自研项目展示 + 自媒体矩阵
 * 数据来自 src/navsphere/content/projects.json，改内容不需要动组件
 */
export function FeaturedProjects({ siteData }: { siteData: SiteConfig }) {
  const projects = (projectsData.projects ?? []) as Project[]
  const channels = (projectsData.channels ?? []) as Channel[]

  return (
    <div className="space-y-8">
      <section aria-labelledby="projects-heading">
        <div className="mb-3 flex items-end justify-between gap-4">
          <div>
            <h2 id="projects-heading" className="text-base font-medium tracking-tight">
              开发与运维的项目
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              面向一线教学场景自研并长期维护，覆盖成长记录、题库答题、成绩统计与课例学习。
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {projects.map((project) => {
            const accent = accentOf(project.accent)
            const isSoon = project.status === 'soon'
            return (
              <a
                key={project.id}
                href={project.url}
                target="_blank"
                rel="noopener noreferrer"
                className={cn(
                  'group relative flex flex-col overflow-hidden rounded-xl border bg-card p-4 shadow-sm transition-all',
                  'hover:-translate-y-0.5 hover:shadow-md',
                  accent.glow,
                )}
              >
                <span className={cn('absolute inset-x-0 top-0 h-0.5', accent.bar)} />

                <div className="mb-2 flex items-start justify-between gap-2">
                  <h3 className="text-sm font-semibold leading-tight">{project.name}</h3>
                  {isSoon ? (
                    <span className="shrink-0 rounded-full border border-dashed px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
                      即将上线
                    </span>
                  ) : (
                    <ExternalLink className="h-3.5 w-3.5 shrink-0 text-muted-foreground transition-colors group-hover:text-foreground" />
                  )}
                </div>

                <p className="mb-3 line-clamp-3 text-xs leading-relaxed text-muted-foreground">
                  {project.summary}
                </p>

                <div className="mb-3 flex flex-wrap gap-1.5">
                  {project.highlights.map((tag) => (
                    <span
                      key={tag}
                      className={cn('rounded-md px-1.5 py-0.5 text-[10px] font-medium', accent.chip)}
                    >
                      {tag}
                    </span>
                  ))}
                </div>

                <div className="mt-auto flex items-center justify-between gap-2 border-t pt-2.5 text-[11px] text-muted-foreground">
                  <span className="truncate font-mono">{project.domain}</span>
                  <span className="shrink-0">{project.platforms.join(' · ')}</span>
                </div>
              </a>
            )
          })}
        </div>
      </section>

      <section aria-labelledby="channels-heading">
        <div className="mb-3">
          <h2 id="channels-heading" className="text-base font-medium tracking-tight">
            自媒体
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            公众号持续更新技术文章与教学内容；B 站高频投递课例，与课例汇学打通。
          </p>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {channels
            .filter((channel) => channel.kind !== 'qrcode')
            .map((channel) => (
              <a
                key={channel.id}
                href={channel.url || undefined}
                target={channel.url ? '_blank' : undefined}
                rel="noopener noreferrer"
                aria-disabled={!channel.url}
                className={cn(
                  'group flex flex-col rounded-xl border bg-card p-4 shadow-sm transition-all',
                  channel.url
                    ? 'hover:-translate-y-0.5 hover:border-foreground/20 hover:shadow-md'
                    : 'cursor-default opacity-90',
                )}
              >
                <div className="mb-2 flex items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold">{channel.name}</h3>
                  <span className="shrink-0 rounded-md bg-secondary px-1.5 py-0.5 text-[10px] font-medium text-secondary-foreground">
                    {channel.frequency}
                  </span>
                </div>
                <p className="mb-2 text-xs font-medium text-muted-foreground">{channel.handle}</p>
                <p className="line-clamp-4 text-xs leading-relaxed text-muted-foreground">
                  {channel.summary}
                </p>
                <div className="mt-auto flex items-center gap-1 border-t pt-2.5 text-[11px] text-muted-foreground">
                  {channel.url ? (
                    <>
                      <span>前往主页</span>
                      <ArrowUpRight className="h-3 w-3 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-3 w-3" />
                      <span>同名账号，可在平台内搜索</span>
                    </>
                  )}
                </div>
              </a>
            ))}
        </div>

        {channels
          .filter((channel) => channel.kind === 'qrcode')
          .map((channel) => (
            <div
              key={channel.id}
              className="mt-3 flex flex-col gap-4 rounded-xl border bg-card p-4 shadow-sm sm:flex-row sm:items-center"
            >
              <div className="min-w-0 flex-1">
                <div className="mb-2 flex items-center gap-2">
                  <h3 className="text-sm font-semibold">{channel.name}</h3>
                  <span className="shrink-0 rounded-md bg-secondary px-1.5 py-0.5 text-[10px] font-medium text-secondary-foreground">
                    {channel.frequency}
                  </span>
                  <span className="text-xs font-medium text-muted-foreground">{channel.handle}</span>
                </div>
                <p className="text-xs leading-relaxed text-muted-foreground">{channel.summary}</p>
              </div>
              <div className="flex shrink-0 justify-center sm:justify-end">
                <WechatQrPanel size="sm" />
              </div>
            </div>
          ))}
      </section>
    </div>
  )
}
