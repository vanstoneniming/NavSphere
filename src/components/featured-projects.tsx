import type { SiteConfig } from '@/types/site'
import projectsData from '@/navsphere/content/projects.json'
import { WechatQrPanel } from '@/components/wechat-official-account'
import { ArrowUpRight, ExternalLink, Sparkles } from 'lucide-react'
import { cn } from '@/lib/utils'

interface ProjectTool {
  name: string
  path: string
  desc: string
}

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
  tools?: ProjectTool[]
  /** 快捷入口分组的标题，缺省用「教师工具」 */
  toolsLabel?: string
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

interface Service {
  id: string
  name: string
  url: string
  tagline: string
  summary: string
  tags: string[]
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
  slate: {
    bar: 'bg-slate-500/70',
    chip: 'bg-slate-500/10 text-slate-700 dark:text-slate-300',
    glow: 'group-hover:border-slate-500/40',
  },
}

function accentOf(key: string) {
  return ACCENTS[key] ?? ACCENTS.teal
}

/** 有工具清单的项目，卡片下方展开一组快捷入口 */
function ToolRow({ project }: { project: Project }) {
  if (!project.tools?.length) return null
  return (
    <div className="mb-3 rounded-lg bg-muted/50 p-2">
      <div className="mb-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
        {project.toolsLabel ?? '教师工具'}
      </div>
      <div className="flex flex-wrap gap-1">
        {project.tools.map((tool) => (
          <a
            key={tool.path}
            href={`${project.url}${tool.path}`}
            target="_blank"
            rel="noopener noreferrer"
            title={tool.desc}
            className="rounded border bg-background px-1.5 py-0.5 text-[10px] leading-4 text-foreground/80 transition-colors hover:border-foreground/30 hover:text-foreground"
          >
            {tool.name}
          </a>
        ))}
      </div>
    </div>
  )
}

/**
 * 首页顶部：自研项目展示 + 自媒体矩阵
 * 数据来自 src/navsphere/content/projects.json，改内容不需要动组件
 */
export function FeaturedProjects({ siteData }: { siteData: SiteConfig }) {
  const projects = (projectsData.projects ?? []) as Project[]
  const channels = (projectsData.channels ?? []) as Channel[]
  const services = (projectsData.services ?? []) as Service[]

  return (
    <div className="space-y-8">
      <section aria-labelledby="projects-heading">
        <div className="mb-3 flex items-end justify-between gap-4">
          <div>
            <h2 id="projects-heading" className="text-base font-medium tracking-tight">
              开发与运维的项目
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              面向一线教学场景自研并长期维护，覆盖成长记录、题库答题、成绩统计、课例学习与英语听说读写。
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
          {projects.map((project) => {
            const accent = accentOf(project.accent)
            const isSoon = project.status === 'soon'
            return (
              <div
                key={project.id}
                className={cn(
                  'group relative flex flex-col overflow-hidden rounded-xl border bg-card p-4 shadow-sm transition-all',
                  'hover:-translate-y-0.5 hover:shadow-md',
                  accent.glow,
                )}
              >
                <span className={cn('absolute inset-x-0 top-0 h-0.5', accent.bar)} />

                <div className="mb-2 flex items-start justify-between gap-2">
                  <h3 className="text-sm font-semibold leading-tight">
                    <a
                      href={project.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="hover:underline hover:underline-offset-2"
                    >
                      {project.name}
                    </a>
                  </h3>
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

                <ToolRow project={project} />

                <div className="mt-auto flex items-center justify-between gap-2 border-t pt-2.5 text-[11px] text-muted-foreground">
                  <span className="truncate font-mono">{project.domain}</span>
                  <span className="shrink-0">{project.platforms.join(' · ')}</span>
                </div>
              </div>
            )
          })}
        </div>
      </section>

      {services.length > 0 && (
        <section aria-labelledby="services-heading">
          <div className="mb-3">
            <h2 id="services-heading" className="text-base font-medium tracking-tight">
              对外服务
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              课程视频、教辅与试题的加工服务，固定套餐与报价，可直接下单咨询。
            </p>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {services.map((service) => (
              <a
                key={service.id}
                href={service.url}
                className="group flex flex-col rounded-xl border bg-card p-4 shadow-sm transition-all hover:-translate-y-0.5 hover:border-slate-500/40 hover:shadow-md"
              >
                <div className="mb-1 flex items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold">{service.name}</h3>
                  <span className="flex items-center gap-1 text-[11px] text-muted-foreground">
                    查看服务页
                    <ArrowUpRight className="h-3 w-3 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
                  </span>
                </div>
                <p className="mb-2 text-xs font-medium text-muted-foreground">{service.tagline}</p>
                <p className="mb-3 text-xs leading-relaxed text-muted-foreground">{service.summary}</p>
                <div className="mt-auto flex flex-wrap gap-1.5">
                  {service.tags.map((tag) => (
                    <span
                      key={tag}
                      className="rounded-md bg-slate-500/10 px-1.5 py-0.5 text-[10px] font-medium text-slate-700 dark:text-slate-300"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              </a>
            ))}
          </div>
        </section>
      )}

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
