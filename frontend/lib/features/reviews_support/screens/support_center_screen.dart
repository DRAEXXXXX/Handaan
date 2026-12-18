import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../models/reviews_support_models.dart';
import '../services/reviews_support_repository.dart';

class SupportCenterScreen extends StatefulWidget {
  const SupportCenterScreen({
    super.key,
    this.repository,
    this.initialBookingId,
    this.initialBookingReference,
  });

  final ReviewsSupportRepository? repository;
  final String? initialBookingId;
  final String? initialBookingReference;

  @override
  State<SupportCenterScreen> createState() => _SupportCenterScreenState();
}

class _SupportCenterScreenState extends State<SupportCenterScreen>
    with SingleTickerProviderStateMixin {
  late final ReviewsSupportRepository _repository =
      widget.repository ?? LiveReviewsSupportRepository();
  late final TabController _tabController = TabController(
    length: 2,
    vsync: this,
    initialIndex: widget.initialBookingId != null ? 1 : 0,
  );

  bool _isLoading = true;
  String? _error;
  List<SupportTicketModel> _tickets = const [];
  List<ComplaintModel> _complaints = const [];

  @override
  void initState() {
    super.initState();
    _loadAll();
    if (widget.initialBookingId != null) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) {
          _openNewComplaintDialog(
            bookingId: widget.initialBookingId,
            bookingReference: widget.initialBookingReference,
          );
        }
      });
    }
  }

  @override
  void dispose() {
    _tabController.dispose();
    super.dispose();
  }

  Future<void> _loadAll() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final results = await Future.wait([
        _repository.listMySupportTickets(),
        _repository.listMyComplaints(),
      ]);
      if (!mounted) return;
      setState(() {
        _tickets = (results[0] as SupportTicketPageModel).items;
        _complaints = (results[1] as ComplaintPageModel).items;
        _isLoading = false;
      });
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _error = err.toString();
        _isLoading = false;
      });
    }
  }

  Future<void> _openNewTicketDialog() async {
    final created = await showDialog<SupportTicketModel>(
      context: context,
      barrierDismissible: false,
      builder: (_) => _NewTicketDialog(repository: _repository),
    );
    if (created != null && mounted) {
      await _loadAll();
    }
  }

  Future<void> _openNewComplaintDialog({
    String? bookingId,
    String? bookingReference,
  }) async {
    final created = await showDialog<ComplaintModel>(
      context: context,
      barrierDismissible: false,
      builder: (_) => _NewComplaintDialog(
        repository: _repository,
        bookingId: bookingId,
        bookingReference: bookingReference,
      ),
    );
    if (created != null && mounted) {
      await _loadAll();
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Help & Support'),
        actions: [
          IconButton(
            tooltip: 'Refresh support records',
            icon: const Icon(Icons.refresh),
            onPressed: _isLoading ? null : _loadAll,
          ),
        ],
        bottom: TabBar(
          controller: _tabController,
          tabs: const [
            Tab(text: 'Support Tickets'),
            Tab(text: 'Complaints'),
          ],
        ),
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _isLoading
            ? null
            : () {
                if (_tabController.index == 0) {
                  _openNewTicketDialog();
                } else {
                  _openNewComplaintDialog();
                }
              },
        icon: const Icon(Icons.add),
        label: AnimatedBuilder(
          animation: _tabController,
          builder: (context, _) => Text(
            _tabController.index == 0 ? 'New Ticket' : 'File Complaint',
          ),
        ),
      ),
      body: _buildBody(),
    );
  }

  Widget _buildBody() {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.support_agent, size: 48, color: AppColors.error),
              const SizedBox(height: 12),
              Text(
                'Unable to load support records',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 8),
              Text(_error!, textAlign: TextAlign.center),
              const SizedBox(height: 16),
              ElevatedButton(onPressed: _loadAll, child: const Text('Retry')),
            ],
          ),
        ),
      );
    }

    return TabBarView(
      controller: _tabController,
      children: [
        _buildTicketsTab(),
        _buildComplaintsTab(),
      ],
    );
  }

  Widget _buildTicketsTab() {
    if (_tickets.isEmpty) {
      return const Center(
        child: Text(
          'No support tickets submitted yet.',
          style: TextStyle(color: AppColors.textSecondary),
        ),
      );
    }
    return RefreshIndicator(
      onRefresh: _loadAll,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _tickets.length,
        separatorBuilder: (_, _) => const SizedBox(height: 10),
        itemBuilder: (context, index) {
          final ticket = _tickets[index];
          return Card(
            margin: EdgeInsets.zero,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          '${ticket.ticketReference} • ${ticket.subject}',
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                      ),
                      Chip(
                        label: Text(ticket.status.toUpperCase()),
                        visualDensity: VisualDensity.compact,
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Text(ticket.description),
                  if (ticket.resolutionNotes != null &&
                      ticket.resolutionNotes!.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Text(
                      'Resolution: ${ticket.resolutionNotes!}',
                      style: const TextStyle(
                        color: AppColors.primary,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  ],
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _buildComplaintsTab() {
    if (_complaints.isEmpty) {
      return const Center(
        child: Text(
          'No complaints filed yet.',
          style: TextStyle(color: AppColors.textSecondary),
        ),
      );
    }
    return RefreshIndicator(
      onRefresh: _loadAll,
      child: ListView.separated(
        padding: const EdgeInsets.all(16),
        itemCount: _complaints.length,
        separatorBuilder: (_, _) => const SizedBox(height: 10),
        itemBuilder: (context, index) {
          final complaint = _complaints[index];
          return Card(
            margin: EdgeInsets.zero,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          complaint.subject,
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                      ),
                      Chip(
                        label: Text(complaint.status.toUpperCase()),
                        visualDensity: VisualDensity.compact,
                      ),
                    ],
                  ),
                  if (complaint.bookingReference != null) ...[
                    const SizedBox(height: 4),
                    Text(
                      'Booking: ${complaint.bookingReference}',
                      style: const TextStyle(
                        fontSize: 12,
                        color: AppColors.textMuted,
                      ),
                    ),
                  ],
                  const SizedBox(height: 6),
                  Text(complaint.description),
                  if (complaint.resolutionNotes != null &&
                      complaint.resolutionNotes!.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Text(
                      'Resolution: ${complaint.resolutionNotes!}',
                      style: const TextStyle(
                        color: AppColors.primary,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  ],
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}

class _NewTicketDialog extends StatefulWidget {
  const _NewTicketDialog({required this.repository});

  final ReviewsSupportRepository repository;

  @override
  State<_NewTicketDialog> createState() => _NewTicketDialogState();
}

class _NewTicketDialogState extends State<_NewTicketDialog> {
  final _subjectCtrl = TextEditingController();
  final _descCtrl = TextEditingController();
  String _priority = 'medium';
  bool _submitting = false;
  String? _error;

  @override
  void dispose() {
    _subjectCtrl.dispose();
    _descCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_submitting) return;
    final subject = _subjectCtrl.text.trim();
    final desc = _descCtrl.text.trim();
    if (subject.length < 3 || desc.length < 5) {
      setState(() {
        _error = 'Enter a subject (3+ chars) and description (5+ chars).';
      });
      return;
    }
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final ticket = await widget.repository.submitSupportTicket(
        subject: subject,
        description: desc,
        priority: _priority,
      );
      if (!mounted) return;
      Navigator.of(context).pop(ticket);
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _submitting = false;
        _error = err.toString();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Submit Support Ticket'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: _subjectCtrl,
              maxLength: 200,
              decoration: const InputDecoration(
                labelText: 'Subject',
                counterText: '',
              ),
            ),
            const SizedBox(height: 10),
            DropdownButtonFormField<String>(
              initialValue: _priority,
              decoration: const InputDecoration(labelText: 'Priority'),
              items: const [
                DropdownMenuItem(value: 'low', child: Text('Low')),
                DropdownMenuItem(value: 'medium', child: Text('Medium')),
                DropdownMenuItem(value: 'high', child: Text('High')),
                DropdownMenuItem(value: 'urgent', child: Text('Urgent')),
              ],
              onChanged: _submitting
                  ? null
                  : (v) {
                      if (v != null) setState(() => _priority = v);
                    },
            ),
            const SizedBox(height: 10),
            TextField(
              controller: _descCtrl,
              minLines: 3,
              maxLines: 5,
              maxLength: 4000,
              decoration: const InputDecoration(
                labelText: 'Description',
                counterText: '',
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: 8),
              Text(
                _error!,
                style: const TextStyle(color: AppColors.error, fontSize: 12),
              ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _submitting ? null : () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _submitting ? null : _submit,
          child: Text(_submitting ? 'Submitting...' : 'Submit Ticket'),
        ),
      ],
    );
  }
}

class _NewComplaintDialog extends StatefulWidget {
  const _NewComplaintDialog({
    required this.repository,
    this.bookingId,
    this.bookingReference,
  });

  final ReviewsSupportRepository repository;
  final String? bookingId;
  final String? bookingReference;

  @override
  State<_NewComplaintDialog> createState() => _NewComplaintDialogState();
}

class _NewComplaintDialogState extends State<_NewComplaintDialog> {
  final _subjectCtrl = TextEditingController();
  final _descCtrl = TextEditingController();
  bool _submitting = false;
  String? _error;

  @override
  void dispose() {
    _subjectCtrl.dispose();
    _descCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_submitting) return;
    final subject = _subjectCtrl.text.trim();
    final desc = _descCtrl.text.trim();
    if (subject.length < 3 || desc.length < 5) {
      setState(() {
        _error = 'Enter a subject (3+ chars) and details (5+ chars).';
      });
      return;
    }
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final complaint = await widget.repository.submitComplaint(
        bookingId: widget.bookingId,
        subject: subject,
        description: desc,
      );
      if (!mounted) return;
      Navigator.of(context).pop(complaint);
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _submitting = false;
        _error = err.toString();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(
        widget.bookingReference != null
            ? 'File Complaint (${widget.bookingReference})'
            : 'File a Complaint',
      ),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: _subjectCtrl,
              maxLength: 200,
              decoration: const InputDecoration(
                labelText: 'Subject',
                counterText: '',
              ),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: _descCtrl,
              minLines: 3,
              maxLines: 5,
              maxLength: 4000,
              decoration: const InputDecoration(
                labelText: 'Details',
                counterText: '',
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: 8),
              Text(
                _error!,
                style: const TextStyle(color: AppColors.error, fontSize: 12),
              ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _submitting ? null : () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _submitting ? null : _submit,
          child: Text(_submitting ? 'Submitting...' : 'Submit Complaint'),
        ),
      ],
    );
  }
}
