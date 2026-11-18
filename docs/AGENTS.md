# Project Development Instructions

## Project
Engine Oil Warehouse and Distribution Management System.

## Architecture
- Backend: Existing Python REST API.
- Frontend: Existing frontend implementation.
- Database: Verify from existing code.
- GPS: Inspect existing implementation.

## Business Rules

1. Every customer belongs to the company.
2. Every customer has a primary assigned courier.
3. Orders inherit the customer's assigned courier.
4. Only authorized administrators can reassign customers.
5. Couriers cannot take unauthorized orders.
6. Assignment history must be preserved.
7. Administrators can access all authorized business records.
8. Inventory changes must be recorded.

## Development Rules

- Inspect existing code before changing it.
- Never rewrite the entire application unnecessarily.
- Preserve existing functionality.
- Never change database architecture without approval.
- Maintain API compatibility.
- Validate all inputs.
- Enforce permissions on the backend.
- Test critical functionality.
- Document all significant changes.

## AI Collaboration

Before modifying files:
1. Read this document.
2. Read relevant files in docs/.
3. Inspect the existing implementation.
4. Explain the proposed changes.

After modifying files:
1. List modified files.
2. Explain changes.
3. Report tests performed.
4. Report remaining problems.
5. Update CHANGELOG.md.
