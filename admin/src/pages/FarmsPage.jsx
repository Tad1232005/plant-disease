import { CalendarDays, LoaderCircle, MapPin, Sprout, UserRound, Users, UsersRound } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import DataTable from '../components/common/DataTable.jsx'
import Modal from '../components/common/Modal.jsx'
import PageHeader from '../components/common/PageHeader.jsx'
import StatCard from '../components/common/StatCard.jsx'
import StatusBadge from '../components/common/StatusBadge.jsx'
import { useLanguage } from '../contexts/LanguageContext.jsx'
import { getApiError } from '../services/client.js'
import { adminFarmsApi } from '../services/farms.js'

function unwrapList(payload) {
  if (Array.isArray(payload)) return payload
  return payload?.items || payload?.farms || payload?.users || payload?.data || []
}

function formatDate(value, language) {
  if (!value) return '—'
  const parsed = new Date(value)
  if (Number.isNaN(parsed.valueOf())) return '—'
  return new Intl.DateTimeFormat(language === 'vi' ? 'vi-VN' : 'en-US', { dateStyle: 'short' }).format(parsed)
}

export default function FarmsPage() {
  const { t, language } = useLanguage()
  const [farms, setFarms] = useState([])
  const [total, setTotal] = useState(0)
  const [ownerFilter, setOwnerFilter] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [membersFarm, setMembersFarm] = useState(null)
  const [members, setMembers] = useState([])
  const [membersLoading, setMembersLoading] = useState(false)
  const [membersError, setMembersError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    adminFarmsApi.list({ limit: 100 })
      .then((payload) => {
        if (!active) return
        setFarms(payload.items)
        setTotal(payload.total)
      })
      .catch((err) => { if (active) setError(getApiError(err, t('farms.err_load'))) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [t])

  const rows = useMemo(() => farms.map((farm) => ({
    ...farm,
    owner_name: farm.owner_name || `#${farm.owner_id}`,
  })), [farms])

  const owners = useMemo(() => {
    const map = new Map()
    farms.forEach((farm) => map.set(String(farm.owner_id), farm.owner_name || `#${farm.owner_id}`))
    return [...map.entries()]
      .map(([id, name]) => ({ id, name }))
      .sort((a, b) => a.name.localeCompare(b.name, language))
  }, [farms, language])

  const visibleFarms = useMemo(() => (
    ownerFilter === 'all'
      ? rows
      : rows.filter((farm) => String(farm.owner_id) === ownerFilter)
  ), [rows, ownerFilter])

  const recentCount = useMemo(() => {
    const cutoff = Date.now() - 30 * 24 * 60 * 60 * 1000
    return farms.filter((farm) => new Date(farm.created_at).valueOf() >= cutoff).length
  }, [farms])

  async function openMembers(farm) {
    setMembersFarm(farm)
    setMembers([])
    setMembersError('')
    setMembersLoading(true)
    try {
      setMembers(unwrapList(await adminFarmsApi.members(farm.id)))
    } catch (err) {
      setMembersError(getApiError(err, t('farms.members_error')))
    } finally {
      setMembersLoading(false)
    }
  }

  const columns = [
    {
      key: 'name',
      label: t('farms.col_name'),
      sortable: true,
      render: (value, row) => (
        <div>
          <p className="font-bold text-slate-800 dark:text-slate-100">{value}</p>
          <p className="mt-1 inline-flex items-center gap-1 text-xs text-slate-400 dark:text-slate-500">
            <MapPin size={12} />{row.location_text || t('farms.no_location')}
          </p>
        </div>
      ),
    },
    { key: 'owner_name', label: t('farms.col_owner'), sortable: true },
    {
      key: 'created_at',
      label: t('farms.col_created'),
      sortable: true,
      render: (value) => formatDate(value, language),
    },
  ]

  return (
    <div className="mx-auto max-w-7xl">
      <PageHeader eyebrow={t('farms.eyebrow')} title={t('farms.title')} description={t('farms.desc')} />

      <div className="mb-6 flex items-start gap-3 rounded-2xl border border-sky-100 bg-sky-50 p-4 text-sm text-sky-800 dark:border-sky-900/60 dark:bg-sky-950/40 dark:text-sky-200">
        <Sprout className="mt-0.5 shrink-0" size={19} />
        <p className="leading-6">{t('farms.read_only')}</p>
      </div>

      {error && (
        <div className="mb-6 rounded-2xl border border-rose-100 bg-rose-50 p-4 text-sm text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200">
          {error}
        </div>
      )}

      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <StatCard icon={Sprout} label={t('farms.stat_total')} value={String(total).padStart(2, '0')} tone="green" />
        <StatCard icon={UsersRound} label={t('farms.stat_owners')} value={String(owners.length).padStart(2, '0')} tone="blue" />
        <StatCard icon={CalendarDays} label={t('farms.stat_recent')} value={String(recentCount).padStart(2, '0')} tone="amber" />
      </div>

      <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <label className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
          {t('farms.filter_owner')}
          <select
            value={ownerFilter}
            onChange={(event) => setOwnerFilter(event.target.value)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 outline-none transition focus:border-leaf-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            <option value="all">{t('farms.all_owners')}</option>
            {owners.map((owner) => (
              <option key={owner.id} value={owner.id}>{owner.name}</option>
            ))}
          </select>
        </label>
        <span className="text-xs text-slate-400 dark:text-slate-500">
          {t('farms.showing', { count: visibleFarms.length, total })}
        </span>
      </div>

      {total > farms.length && (
        <p className="mb-4 rounded-xl bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-700 dark:bg-amber-950/40 dark:text-amber-300">
          {t('farms.truncated', { loaded: farms.length, total })}
        </p>
      )}

      <DataTable
        columns={columns}
        data={visibleFarms}
        searchPlaceholder={t('farms.search_placeholder')}
        searchable={!loading}
        actions={(row) => (
          <button
            type="button"
            onClick={() => openMembers(row)}
            className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-slate-500 transition hover:bg-leaf-50 hover:text-leaf-700 dark:hover:bg-slate-800 dark:hover:text-leaf-300"
          >
            <Users size={15} />
            {t('farms.members_btn')}
          </button>
        )}
        emptyTitle={loading ? t('farms.loading') : t('farms.empty')}
        emptyDescription={loading ? t('farms.loading_desc') : t('farms.empty_text')}
      />

      <Modal
        open={Boolean(membersFarm)}
        onClose={() => setMembersFarm(null)}
        title={t('farms.members_title', { name: membersFarm?.name ?? '' })}
        description={t('farms.members_desc')}
        size="lg"
      >
        {membersLoading ? (
          <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
            <LoaderCircle className="animate-spin" size={18} />
            {t('farms.members_loading')}
          </div>
        ) : membersError ? (
          <p className="rounded-2xl border border-rose-100 bg-rose-50 p-4 text-sm text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-200">
            {membersError}
          </p>
        ) : members.length === 0 ? (
          <p className="rounded-2xl bg-slate-50 px-4 py-8 text-center text-sm text-slate-500 dark:bg-slate-800/60 dark:text-slate-400">
            {t('farms.members_empty')}
          </p>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {members.map((member) => {
              const memberUser = member.user || {}
              const displayName = memberUser.full_name || memberUser.username || `#${member.user_id}`
              return (
                <div key={member.id} className="flex items-center justify-between gap-3 py-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-leaf-50 text-leaf-700 dark:bg-leaf-900/40 dark:text-leaf-300">
                      <UserRound size={17} />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-bold text-slate-800 dark:text-slate-100">{displayName}</p>
                      <p className="truncate text-xs text-slate-400">
                        @{memberUser.username || `#${member.user_id}`}{memberUser.email ? ` • ${memberUser.email}` : ''}
                      </p>
                      <p className="mt-0.5 truncate text-xs text-slate-400 dark:text-slate-500">
                        {t('farms.members_joined', { date: formatDate(member.created_at, language) })}
                      </p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <span className="hidden text-xs text-slate-400 sm:inline">
                      {t('roles.' + (memberUser.role || 'user'))}
                    </span>
                    <StatusBadge value={memberUser.status || 'active'} />
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </Modal>
    </div>
  )
}
