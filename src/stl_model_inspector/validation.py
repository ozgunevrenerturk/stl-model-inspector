"""Opt-in policy checks; never treat unperformed diagnostics as successful."""
def failures(report, *, watertight=False, non_manifold=False, degenerate=False, required=(), max_faces=None):
    errors=[]
    if watertight and not report['closed_consistent_edges']: errors.append('closed_consistent_edges required')
    if non_manifold and (report['non_manifold_edges'] or report.get('non_manifold_vertices',0)): errors.append('non-manifold topology')
    if degenerate and report['issues']['degenerate_faces']: errors.append('degenerate faces')
    for check in required:
        if check in report['not_checked']: errors.append('not checked: '+check)
    if max_faces is not None and report['triangle_count']>max_faces: errors.append('face limit exceeded')
    return errors
