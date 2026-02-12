import React, { useMemo } from 'react'
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  flexRender,
} from '@tanstack/react-table'

function ItemsTable({ items, onDeleteItem }) {
  const handleDelete = (itemId, itemTitle) => {
    if (window.confirm(`Delete "${itemTitle}"?`)) {
      onDeleteItem(itemId)
    }
  }

  const columns = useMemo(
    () => [
      {
        accessorKey: 'marketplace',
        header: 'Source',
        cell: ({ getValue }) => {
          const marketplace = getValue().toUpperCase()
          const colors = {
            'EBAY': '#E53238',
            'MPB': '#00A3E0',
            'KEH': '#FF6B35',
            'CAMERAWEST': '#9B59B6',
            'LEICAMIAMI': '#E74C3C',
            'LEICABOSTON': '#3498DB',
            'VICTORY': '#2ECC71',
            'BH': '#F39C12',
            'ADORAMA': '#16A085',
            'USEDPHOTOPRO': '#8E44AD'
          }
          return (
            <span style={{
              padding: '4px 8px',
              borderRadius: '4px',
              backgroundColor: colors[marketplace] || '#888',
              color: 'white',
              fontSize: '0.8em',
              fontWeight: 'bold',
              whiteSpace: 'nowrap'
            }}>
              {marketplace}
            </span>
          )
        },
      },
      {
        accessorKey: 'title',
        header: 'Title',
        cell: ({ row, getValue }) => (
          <a href={row.original.url} target="_blank" rel="noopener noreferrer">
            {getValue()}
          </a>
        ),
      },
      {
        accessorKey: 'condition',
        header: 'Condition',
      },
      {
        accessorKey: 'price',
        header: 'Price',
        cell: ({ getValue }) => `$${getValue().toFixed(2)}`,
      },
      {
        accessorKey: 'shipping_cost',
        header: 'Shipping',
        cell: ({ getValue }) => {
          const cost = getValue()
          return cost === 0 ? 'Free' : `$${cost.toFixed(2)}`
        },
      },
      {
        accessorKey: 'total_cost',
        header: 'Total',
        cell: ({ getValue }) => `$${getValue().toFixed(2)}`,
      },
      {
        accessorKey: 'seller_name',
        header: 'Seller',
      },
      {
        accessorKey: 'seller_rating',
        header: 'Rating',
        cell: ({ getValue }) => {
          const rating = getValue()
          return rating ? `${rating.toFixed(1)}%` : 'N/A'
        },
      },
      {
        accessorKey: 'item_location',
        header: 'Location',
      },
      {
        accessorKey: 'status',
        header: 'Status',
        cell: ({ row }) => {
          const firstSeen = new Date(row.original.first_seen)
          const lastUpdated = new Date(row.original.last_updated)
          const isActive = row.original.is_active
          const hoursSinceFirst = (Date.now() - firstSeen) / (1000 * 60 * 60)

          let status, color, bgColor
          if (!isActive) {
            status = 'Missing'
            color = '#721c24'
            bgColor = '#f8d7da'
          } else if (hoursSinceFirst < 24) {
            status = 'New'
            color = '#155724'
            bgColor = '#d4edda'
          } else {
            status = 'Existing'
            color = '#004085'
            bgColor = '#cce5ff'
          }

          return (
            <span style={{
              padding: '4px 8px',
              borderRadius: '4px',
              backgroundColor: bgColor,
              color: color,
              fontSize: '0.85em',
              fontWeight: 'bold',
              whiteSpace: 'nowrap'
            }}>
              {status}
            </span>
          )
        },
      },
      {
        accessorKey: 'last_updated',
        header: 'Last Checked',
        cell: ({ getValue }) => {
          const date = new Date(getValue())
          const now = new Date()
          const hoursSince = (now - date) / (1000 * 60 * 60)

          if (hoursSince < 1) {
            return 'Just now'
          } else if (hoursSince < 24) {
            return `${Math.floor(hoursSince)}h ago`
          } else {
            return date.toLocaleDateString()
          }
        },
      },
      {
        accessorKey: 'first_seen',
        header: 'First Seen',
        cell: ({ getValue }) => new Date(getValue()).toLocaleDateString(),
      },
      {
        id: 'actions',
        header: 'Actions',
        cell: ({ row }) => (
          <button
            onClick={() => handleDelete(row.original.id, row.original.title)}
            style={{
              padding: '4px 8px',
              backgroundColor: '#dc3545',
              color: 'white',
              border: 'none',
              borderRadius: '4px',
              cursor: 'pointer',
              fontSize: '0.85em',
              fontWeight: 'bold'
            }}
            title="Delete this item"
          >
            Delete
          </button>
        ),
      },
    ],
    [onDeleteItem]
  )

  const table = useReactTable({
    data: items,
    columns,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  })

  if (items.length === 0) {
    return <div className="loading">No items found. Try running a scan.</div>
  }

  return (
    <table>
      <thead>
        {table.getHeaderGroups().map(headerGroup => (
          <tr key={headerGroup.id}>
            {headerGroup.headers.map(header => (
              <th
                key={header.id}
                onClick={header.column.getToggleSortingHandler()}
                style={{ cursor: 'pointer' }}
              >
                {flexRender(header.column.columnDef.header, header.getContext())}
                {{
                  asc: ' 🔼',
                  desc: ' 🔽',
                }[header.column.getIsSorted()] ?? null}
              </th>
            ))}
          </tr>
        ))}
      </thead>
      <tbody>
        {table.getRowModel().rows.map(row => (
          <tr key={row.id}>
            {row.getVisibleCells().map(cell => (
              <td key={cell.id}>
                {flexRender(cell.column.columnDef.cell, cell.getContext())}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default ItemsTable
