using CareerBlingo.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace CareerBlingo.Api.Data;

public class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    public DbSet<Company> Companies => Set<Company>();
    public DbSet<Recruiter> Recruiters => Set<Recruiter>();
    public DbSet<Opportunity> Opportunities => Set<Opportunity>();
    public DbSet<OutreachMessage> OutreachMessages => Set<OutreachMessage>();
    public DbSet<ReplyDraft> ReplyDrafts => Set<ReplyDraft>();
    public DbSet<StarStory> StarStories => Set<StarStory>();
    public DbSet<CodingProblem> CodingProblems => Set<CodingProblem>();
    public DbSet<InterviewRound> InterviewRounds => Set<InterviewRound>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<Company>()
            .HasIndex(c => c.NormalizedName)
            .IsUnique();

        modelBuilder.Entity<Opportunity>()
            .HasOne(o => o.Company)
            .WithMany(c => c.Opportunities)
            .HasForeignKey(o => o.CompanyId)
            .OnDelete(DeleteBehavior.SetNull);

        modelBuilder.Entity<Opportunity>()
            .HasOne(o => o.Recruiter)
            .WithMany(r => r.Opportunities)
            .HasForeignKey(o => o.RecruiterId)
            .OnDelete(DeleteBehavior.SetNull);

        modelBuilder.Entity<OutreachMessage>()
            .HasOne(m => m.Opportunity)
            .WithMany(o => o.OutreachMessages)
            .HasForeignKey(m => m.OpportunityId)
            .OnDelete(DeleteBehavior.SetNull);

        modelBuilder.Entity<ReplyDraft>()
            .HasOne(d => d.OutreachMessage)
            .WithMany(m => m.ReplyDrafts)
            .HasForeignKey(d => d.OutreachMessageId)
            .OnDelete(DeleteBehavior.Cascade);

        modelBuilder.Entity<InterviewRound>()
            .HasOne(r => r.Opportunity)
            .WithMany()
            .HasForeignKey(r => r.OpportunityId)
            .OnDelete(DeleteBehavior.SetNull);

        if (Database.IsNpgsql())
        {
            modelBuilder.Entity<OutreachMessage>(e =>
            {
                e.Property(m => m.ParsedHeadersJson).HasColumnType("jsonb");
                e.Property(m => m.ExtractedDataJson).HasColumnType("jsonb");
                e.Property(m => m.VerificationReportJson).HasColumnType("jsonb");
            });
            modelBuilder.Entity<ReplyDraft>()
                .Property(d => d.SelectedQuestionsJson)
                .HasColumnType("jsonb");
            modelBuilder.Entity<StarStory>()
                .Property(s => s.TagsJson)
                .HasColumnType("jsonb");
        }
    }
}
