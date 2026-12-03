import { apiRequest } from "./api-client";

export type ContactResponse = {
    id: string;
    contact_user_id: string;
    username: string;
    phone_number: string;
    display_name: string | null;
    created_at: string;
}

export type CreateContactRequest = {
    phone_number: string;
}

export async function getMyContacts() {
    return apiRequest<ContactResponse[]>("/api/v1/contacts", {
        method: "GET",
    });

}

export async function addContact(data: CreateContactRequest) {
    return apiRequest<ContactResponse>("/api/v1/contacts", {
        method: "POST",
        body: JSON.stringify(data)
    });
}

export async function removeContact(contactId: string) {
    return apiRequest<void>(`/api/v1/contacts/${contactId}`, {
        method: "DELETE"
    });
}