import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { BaseChartDirective } from 'ng2-charts';
import { ChartConfiguration, ChartData } from 'chart.js';
import { AuthService } from '../../services/auth/auth';

@Component({
  selector: 'app-admin-dashboard',
  standalone: true,
  imports: [CommonModule, RouterModule, BaseChartDirective],
  templateUrl: './admin-dashboard.html',
  styleUrl: './admin-dashboard.css'
})
export class AdminDashboardComponent implements OnInit {
  overview: any = {
    total_users: 0,
    roles: { ADMIN: 0, USER: 0, CLIENT: 0 },
    total_listings: 0,
    categories: {},
    total_bookings: 0,
    booked_revenue: 0,
    pending_subscriptions: 0,
    recent_bookings: []
  };

  roleChartData: ChartData<'doughnut'> = {
    labels: ['Admin', 'Couple', 'Vendor'],
    datasets: [{
      data: [0, 0, 0],
      backgroundColor: ['#D4AF37', '#7B5C8E', '#2F5A8F'],
      borderWidth: 0,
      borderRadius: 6,
      spacing: 4
    }]
  };

  roleChartOptions: ChartConfiguration<'doughnut'>['options'] = {
    responsive: true,
    maintainAspectRatio: false,
    cutout: '70%',
    plugins: {
      legend: {
        position: 'bottom',
        labels: { usePointStyle: true, padding: 16, font: { family: 'Montserrat', size: 12 } }
      }
    }
  };

  categoryChartData: ChartData<'bar'> = {
    labels: [],
    datasets: [{
      label: 'Listings',
      data: [],
      backgroundColor: 'rgba(123, 92, 142, 0.85)',
      hoverBackgroundColor: '#D4AF37',
      borderRadius: 8,
      barThickness: 28
    }]
  };

  categoryChartOptions: ChartConfiguration<'bar'>['options'] = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { display: false } },
    scales: {
      x: { grid: { display: false }, ticks: { font: { family: 'Montserrat', size: 11 } } },
      y: { beginAtZero: true, grid: { color: 'rgba(125, 111, 131, 0.12)' }, ticks: { stepSize: 1 } }
    }
  };

  constructor(public authService: AuthService) {}

  ngOnInit() {
    this.authService.getAdminOverview().subscribe(ov => {
      this.overview = ov;
      this.roleChartData = {
        ...this.roleChartData,
        datasets: [{
          ...this.roleChartData.datasets[0],
          data: [ov.roles?.ADMIN || 0, ov.roles?.USER || 0, ov.roles?.CLIENT || 0]
        }]
      };
      const cats = ov.categories || {};
      this.categoryChartData = {
        labels: Object.keys(cats),
        datasets: [{
          ...this.categoryChartData.datasets[0],
          data: Object.values(cats) as number[]
        }]
      };
    });
  }
}
